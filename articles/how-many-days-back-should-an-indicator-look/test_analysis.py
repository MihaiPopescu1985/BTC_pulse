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


def lengths(analysis, **changed):
    """Seven lengths that say as much as each other, but for those named."""
    same = {"agreement": 0.4, "above_zero": True, "differs": False,
            "first_half": 0.4, "second_half": 0.4}
    return {days: same | changed.get(f"d{days}", {}) for days in analysis.LENGTHS}


BETTER = {"agreement": 0.5, "differs": True, "first_half": 0.5, "second_half": 0.5}


@pytest.mark.parametrize("changed, name, days", [
    ({}, "keep", 21),
    ({"d7": BETTER}, "change", 7),
    ({"d7": BETTER, "d14": BETTER | {"agreement": 0.6}}, "change", 14),
    ({"d7": BETTER, "d14": BETTER}, "change", 7),
    ({"d7": BETTER | {"differs": False}}, "keep", 21),
    ({"d7": BETTER | {"agreement": 0.44}}, "keep", 21),
    ({"d7": BETTER | {"second_half": 0.39}}, "keep", 21),
    ({"d182": {"agreement": 0.1, "differs": True}}, "keep", 21),
])
def test_a_length_changes_only_when_every_condition_holds(analysis, changed, name, days):
    found = analysis.result(lengths(analysis, **changed), 21)
    assert (found["name"], found["days"]) == (name, days)


def test_nothing_above_zero_cannot_be_measured(analysis):
    silent = {days: one | {"above_zero": False} for days, one in lengths(analysis, d7=BETTER).items()}
    assert analysis.result(silent, 21) == {"line": 1, "name": "cannot be measured", "days": 21}


def test_the_parts_average_to_the_agreement(analysis):
    random = analysis.numpy.random.default_rng(1)
    one = random.normal(size=910)
    other = one + random.normal(size=910)
    parts = analysis.parts(one, other)
    assert parts.mean() == pytest.approx(analysis.agreement(one, other))
    assert analysis.blocks(parts).mean() == pytest.approx(parts.mean())
    assert len(analysis.blocks(parts)) == 10


def test_no_rank_uses_a_day_it_could_not_know(analysis):
    """The days after the span asked about can be anything."""
    numpy = analysis.numpy
    values = numpy.random.default_rng(1).normal(size=500)
    judged = range(400, 410)
    now, ahead = analysis.ranks_now(values, judged), analysis.ranks_ahead(values, judged, 28)
    later = values.copy()
    later[410:] = 99
    assert (analysis.ranks_now(later, judged) == now).all()
    # The next days are ranked among spans that had ended, never among later ones.
    assert analysis.ranks_ahead(later, judged, 28).min() == 100
    assert ahead.min() < 100


def test_a_day_without_a_change_keeps_the_direction(analysis):
    numpy = analysis.numpy
    turned = analysis.turned(numpy.asarray([numpy.nan, 1.0, 0.0, 1.0, -1.0, 0.0, 1.0]))
    assert turned[2:].tolist() == [0, 0, 1, 0, 1]


def test_the_properties_are_what_they_say(analysis):
    closes = [100.0, 110.0, 100.0, 110.0, 121.0]
    rows = [{"close": close, "volume": volume} for close, volume in zip(closes, [1, 2, 3, 4, 5])]
    value = analysis.properties(rows)
    assert value["trading"](2)[-1] == 4.5
    # Up, down, up, up by the same step.
    assert value["straightness"](4)[-1] == pytest.approx(0.5)
    assert value["falls"](4)[-1] == pytest.approx(0.25)
    assert value["turning"](3)[-1] == pytest.approx(2 / 3)
    assert value["wildness"](2)[-1] == pytest.approx(0, abs=1e-12)


def test_the_figure_draws_the_agreements_the_results_hold(analysis):
    results = json.loads(RESULTS.read_text("utf-8"))
    chart = results["charts"]["agreement"]
    groups = {name: (values, present) for name, values, present in chart["groups"]}
    held = results["numbers"]["properties"]["turning"]
    assert groups["Turning"] == (
        [held["lengths"][f"days_{days}"]["agreement"] for days in chart["lengths"]], held["present"])
    assert len(groups) == len(results["numbers"]["properties"])


def test_what_the_text_says_in_words_is_in_the_results():
    """No citation holds these sentences to the figures, so this does."""
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]["properties"]
    names = {name: one["result"]["name"] for name, one in held.items()}
    assert names == {"trading": "keep", "wildness": "keep", "falls": "keep",
                     "turning": "cannot be measured", "straightness": "cannot be measured"}
    falls = held["falls"]["lengths"]
    assert [days for days, one in falls.items() if one["above_zero"]] == ["days_14", "days_7"]
    assert held["trading"]["lengths"]["days_182"]["differs"]
    straight = held["straightness"]["lengths"]
    assert max(one["agreement"] for one in straight.values()) < 0
    assert min(straight, key=lambda days: straight[days]["agreement"]) == "days_49"
    ahead = held["wildness"]["also_ahead"]
    assert max(ahead["days_14"], key=ahead["days_14"].get) == "days_14"
    assert max(ahead["days_56"], key=ahead["days_56"].get) == "days_49"
    assert held["wildness"]["best"]["agreement"] == 7
    assert falls["days_21"]["agreement"] > falls["days_7"]["agreement"]


def test_the_blocks_are_cut_in_every_place_once(analysis):
    numpy = analysis.numpy
    noise = numpy.random.default_rng(1).normal(size=2 * 91 * 10)
    cut = analysis.cut_elsewhere({7: noise + 1, 14: noise})
    assert cut == {"places": 91, "above_zero": 91, "not_zero": 91}
    # Far below zero is not above it.
    assert analysis.cut_elsewhere({7: noise - 1})["above_zero"] == 0
