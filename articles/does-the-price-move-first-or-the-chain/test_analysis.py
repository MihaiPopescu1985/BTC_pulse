"""The committed results are what the analysis computes, not what it once did.

Reruns `analysis.py` into a temporary file and compares that with the
`results.json` beside this test. Two failures with two meanings: the values
differ, or the values agree and the bytes do not, which is the writer losing
its determinism.

The analysis reads the datasets over the network. They are cached under
`.cache/`, which is not committed, so the first run of a fresh clone is the
slow one.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results.json"

# A draft may not have run its analysis yet, and the template never does. That
# is not a failing test; publishing is what requires the full shape.
pytestmark = pytest.mark.skipif(
    not RESULTS.exists(), reason="no results.json: the analysis has not been run",
)


@pytest.fixture(scope="module")
def analysis():
    """`analysis.py` beside this test, loaded by path.

    By path and under a name of its own, because every article has a file of
    this name and two of them must not become one module in a single run.
    """
    spec = importlib.util.spec_from_file_location(
        f"analysis_{HERE.name.replace('-', '_')}", HERE / "analysis.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_results_are_what_the_analysis_computes(analysis, tmp_path):
    produced = tmp_path / "results.json"
    analysis.main(produced)

    computed = json.loads(produced.read_text("utf-8"))
    committed = json.loads(RESULTS.read_text("utf-8"))
    assert computed == committed

    assert produced.read_bytes() == RESULTS.read_bytes(), (
        "the same values written differently: the writer is not deterministic"
    )


def test_the_results_say_which_data_they_came_from(analysis):
    meta = json.loads(RESULTS.read_text("utf-8"))["meta"]
    assert meta["dataset_commit"] == analysis.DATASET_COMMIT
    assert meta["last_day"] == analysis.LAST_DAY
    assert meta["n"] > 0
    assert meta["python"] and meta["libraries"]


def test_the_results_say_what_may_be_done_with_them(analysis):
    """One of the two licence notes, and not a sentence of someone's own.

    The price series is Binance's and we grant nothing on it, so results
    computed from it cannot be dedicated to the public domain here. Which of
    the two applies is the analysis's answer, in `price_derived`; this only
    checks that the file says one of them, exactly.
    """
    meta = json.loads(RESULTS.read_text("utf-8"))["meta"]
    assert meta["license"] in {
        analysis.ANALYSIS_LICENSE,
        analysis.PRICE_DERIVED_LICENSE,
    }


# ---- the rules, on numbers made up here -------------------------------------

SAYS, LITTLE, OPEN = "says something", "says little", "open"


@pytest.mark.parametrize("r, low, high, halves, name", [
    (0.12, 0.05, 0.19, (0.1, 0.1), SAYS),
    (-0.12, -0.19, -0.05, (-0.1, -0.1), SAYS),
    (0.12, 0.05, 0.19, (0.3, -0.01), OPEN),
    (0.12, -0.01, 0.25, (0.1, 0.1), OPEN),
    # Surely there, and too small to matter or to be sure that it is small.
    (0.09, 0.03, 0.15, (0.1, 0.1), OPEN),
    (0.04, 0.01, 0.07, (0.1, 0.1), LITTLE),
    (0.0, -0.1, 0.05, (0.1, 0.1), OPEN),
])
def test_a_test_gets_the_result_that_is_written_down(analysis, r, low, high, halves, name):
    assert analysis.named(r, low, high, halves) == name


@pytest.mark.parametrize("price, chain, name", [
    (SAYS, LITTLE, "price first"), (LITTLE, SAYS, "chain first"), (SAYS, SAYS, "both ways"),
    (LITTLE, LITTLE, "neither"), (SAYS, OPEN, "open"), (OPEN, LITTLE, "open"), (OPEN, OPEN, "open")])
def test_a_pair_is_first_only_when_the_other_way_is_small(analysis, price, chain, name):
    assert analysis.pair(price, chain) == name


@pytest.mark.parametrize("pairs, answer", [
    (["both ways", "neither"], "it goes both ways"),
    (["price first", "chain first"], "it goes both ways"),
    (["price first", "open"], "the price moves first"),
    (["chain first", "neither"], "the chain moves first"),
    (["neither", "neither"], "neither says much about the other's next day"),
    (["neither", "open"], "open"),
])
def test_the_answer_is_the_first_line_that_fits(analysis, pairs, answer):
    assert analysis.answer(pairs) == answer


def test_usual_is_the_month_before_and_not_the_day_itself(analysis):
    values = analysis.numpy.asarray([1.0] * 28 + [5.0, 1.0])
    found = analysis.against_usual(values)
    assert analysis.numpy.isnan(found[:28]).all()
    assert found[28] == pytest.approx(4)
    assert found[29] == pytest.approx(1 - 32 / 28)


def test_one_that_follows_a_day_later_is_found_that_way_round(analysis):
    numpy = analysis.numpy
    random = numpy.random.default_rng(1)
    first = random.normal(size=1500)
    second = random.normal(size=1500)
    second[1:] += first[:-1]
    weekday = numpy.arange(1500) % 7
    forward, back = (analysis.says(*pair, weekday) for pair in ((first, second), (second, first)))
    assert forward["result"] == SAYS and forward["r"] > 0.5
    assert back["result"] != SAYS and abs(back["r"]) < 0.1


def test_what_the_past_already_says_does_not_count(analysis):
    """A copy of today says nothing new about tomorrow."""
    numpy = analysis.numpy
    random = numpy.random.default_rng(1)
    own = numpy.zeros(1500)
    for day in range(1, 1500):
        own[day] = 0.8 * own[day - 1] + random.normal()
    copy = own + 0.01 * random.normal(size=1500)
    assert numpy.corrcoef(copy[:-1], own[1:])[0, 1] > 0.7
    assert abs(analysis.says(copy, own, numpy.arange(1500) % 7)["r"]) < 0.1


def test_the_measures_are_of_the_day_they_stand_on(analysis):
    data = analysis.published()
    values = analysis.measures(data)
    assert set(values) == {*analysis.PRICE, *analysis.CHAIN}
    assert {len(one) for one in values.values()} == {len(data["price"])}
    last, before = data["amounts"][-1], data["addresses"][-2:]
    assert last["date"] == data["price"][-1]["date"] == analysis.LAST_DAY
    log = analysis.numpy.log
    assert values["bitcoin_moved"][-1] == pytest.approx(log(last["amount"]))
    holding = [sum(value for name, value in row.items() if name.startswith("addresses with"))
               for row in before]
    assert values["addresses"][-1] == pytest.approx(log(holding[1] / holding[0]))


def test_the_rules_find_nothing_where_nothing_is(analysis):
    assert analysis.made_up(1)["nothing to do with each other"] == (LITTLE, LITTLE)


def test_the_figures_draw_what_the_results_hold():
    results = json.loads(RESULTS.read_text("utf-8"))
    for price, groups in results["charts"]["nextday"]["groups"].items():
        held = results["numbers"][price]["each"]
        assert len(groups) == len(held) == 7
        moved = dict(groups)["Bitcoin moved"]
        assert moved[1:] == [held["bitcoin_moved"][way]["r"]
                             for way in ("price_about_chain", "chain_about_price")]


def test_what_the_text_says_in_words_is_in_the_results():
    """No citation holds these sentences to the figures, so this does."""
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    far, way = held["how_far"], held["which_way"]
    assert far["answer"] == way["answer"] == "open"
    assert held["results"]["says_something"] == 0
    # The chain says little about which way, in all seven.
    assert {one["chain_about_price"]["result"] for one in way["each"].values()} == {LITTLE}
    assert {name for name, one in way["each"].items()
            if one["price_about_chain"]["result"] == OPEN} == {"fee_rate", "transactions"}
    assert {name for name, one in far["each"].items() if one["pair"] == "neither"} == {
        "transactions", "splitting", "addresses"}
    # Surely there, and small.
    small = [one[name] for side in (far, way) for one in side["each"].values()
             for name in ("price_about_chain", "chain_about_price")
             if one[name]["low"] * one[name]["high"] > 0]
    assert len(small) == 6 and all(one["result"] == OPEN and one["r"] < 0.1 for one in small)
    # Three stand out on the same day, for how far, and none for which way.
    same = {name: one["price_about_chain"]["same_day"] for name, one in far["each"].items()}
    assert sorted(same, key=same.get)[-3:] == ["fee_rate", "very_large", "bitcoin_moved"]
    assert max(abs(one[name]["same_day"]) for one in way["each"].values()
               for name in ("price_about_chain", "chain_about_price")) < 0.05
    assert [sum(one[name]["low"] * one[name]["high"] > 0 for side in (far, way)
                for one in side["each"].values())
            for name in ("price_about_chain", "chain_about_price")] == [4, 2]
    # Which side of each pair is small, for how far.
    assert {name: (one["price_about_chain"]["result"], one["chain_about_price"]["result"])
            for name, one in far["each"].items() if one["pair"] == OPEN} == {
        "bitcoin_moved": (OPEN, OPEN), "very_large": (OPEN, OPEN),
        "fee_rate": (OPEN, LITTLE), "largest_holders": (LITTLE, OPEN)}
    # Less than half is left the day after.
    assert all(far["each"][name][side]["r"] < far["each"][name][side]["same_day"] / 2
               for name in ("bitcoin_moved", "very_large")
               for side in ("price_about_chain", "chain_about_price"))
    # The one link of the next seven days that reaches 0.1.
    assert [(name, side) for price in (far, way) for name, one in price["each"].items()
            for side in ("price_about_chain", "chain_about_price")
            if abs(one[side]["next_seven_days"]) >= 0.1] == [("bitcoin_moved", "chain_about_price")]
