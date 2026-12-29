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


@pytest.mark.parametrize("ahead, line", [
    ([0.95, 1.0], 1), ([0.05, 0.0], 2), ([0.94, 1.0], 3), ([0.05, 0.06], 3), ([0.0, 1.0], 3),
])
def test_the_answer_is_the_line_of_the_table_that_fits(analysis, ahead, line):
    assert analysis.answer(ahead)["line"] == line


def test_an_indicator_holds_when_it_says_up_and_pays_for_every_trade(analysis):
    numpy = analysis.numpy
    moves = numpy.asarray([0.1, -0.2, 0.3, 0.4])
    holds = numpy.asarray([[True] * 4, [False] * 4, [True, False, True, True]])
    fee = numpy.log(1 - analysis.COST)
    # One that always holds is the rival; one that never does kept its money.
    assert numpy.log(analysis.against_holding(analysis.traded(holds, moves), moves)) == (
        pytest.approx([0, -0.6 - fee, 0.2 + 2 * fee]))
    dear = numpy.log(1 - 0.01)
    assert numpy.log(analysis.against_holding(analysis.traded(holds, moves), moves, 0.01)) == (
        pytest.approx([0, -0.6 - dear, 0.2 + 2 * dear]))
    assert analysis.share_right(holds, moves).tolist() == [0.75, 0.25, 1.0]


def test_the_indicators_are_spread_alike_and_only_the_slow_ones_remember(analysis):
    numpy = analysis.numpy
    for keeps in analysis.KINDS.values():
        made = analysis.useless(numpy.random.default_rng(1), keeps, 200)
        assert made.shape == (analysis.INDICATORS, 200)
        assert made[:, 0].std() == pytest.approx(1, abs=0.1)
        assert made[:, -1].std() == pytest.approx(1, abs=0.1)
        assert numpy.corrcoef(made[:, 100], made[:, 101])[0, 1] == pytest.approx(keeps, abs=0.1)


def test_the_best_is_chosen_without_the_years_after(analysis):
    numpy = analysis.numpy
    changes = numpy.random.default_rng(2).normal(0, 0.03, 400)
    other = numpy.concatenate((changes[:200], -changes[200:]))
    one, two = (analysis.search(moves, 0.95, [3]) for moves in (changes, other))
    assert one["searched"]["money"].tolist() == two["searched"]["money"].tolist()
    # The same indicators on the opposite days are right where they were wrong.
    assert one["after"]["right"] + two["after"]["right"] == pytest.approx(1)


def test_more_tries_never_make_the_best_one_worse(analysis):
    changes = analysis.numpy.random.default_rng(4).normal(0, 0.03, 400)
    money = analysis.search(changes, 0.0, [5])["searched"]["money"]
    assert (analysis.numpy.diff(money) >= 0).all()


def test_the_bar_is_what_the_luckiest_goes_above_one_time_in_twenty(analysis):
    numpy = analysis.numpy
    moves = numpy.asarray([1.0, -1.0] * 854)
    guesses = numpy.random.default_rng(6).binomial(1708, 0.5, (20_000, 100)).max(axis=1) / 1708
    assert numpy.mean(guesses > analysis.bar(moves, 100)) == pytest.approx(0.05, abs=0.015)
    assert analysis.bar(moves) < analysis.bar(moves, 100)


def test_a_price_that_mostly_rises_makes_the_bar_harder_than_a_coins(analysis):
    numpy = analysis.numpy
    moves = numpy.asarray([1.0] * 900 + [-1.0] * 808)
    random = numpy.random.default_rng(9)
    for chance, luck in ((900 / 1708, analysis.bar(moves)), (0.5, analysis.bar(moves, 1, 0.5))):
        guesses = random.binomial(1708, chance, 20_000) / 1708
        assert numpy.mean(guesses > luck) == pytest.approx(0.05, abs=0.01)
    assert analysis.bar(moves, 1, 0.5) < analysis.bar(moves)


def test_the_move_is_measured_apart_on_the_days_it_was_right(analysis):
    numpy = analysis.numpy
    moves = numpy.log([1.1, 0.8, 1.3, 0.9])
    found = analysis.move_when_right(numpy.asarray([True, False, False, True]), moves)
    assert found == pytest.approx([0.15, 0.2])


def test_swapping_the_years_is_the_same_search_from_the_other_side(analysis):
    changes = analysis.numpy.random.default_rng(7).normal(0, 0.03, 400)
    found = analysis.search(changes, 0.0, [8])
    chosen, before = found["swapped"]
    assert chosen >= found["after"]["money"].max()
    assert before <= found["searched"]["money"][-1], "that one was the best of its own years"
    assert found["costs"]["high"] < found["searched"]["money"][-1] < found["costs"]["none"]


def test_the_figure_draws_the_money_the_text_cites():
    results = json.loads(RESULTS.read_text("utf-8"))
    kinds = results["numbers"]["kinds"]
    rows = dict(results["charts"]["tries"]["groups"])
    assert results["charts"]["tries"]["kinds"] == ["jumpy", "slow"]
    for name, part, best in (("1 try", "searched", 1), ("10 tries", "searched", 10),
                             ("100 tries", "searched", 100), ("1,000 tries", "searched", 1000),
                             ("Years after", "after", 1000)):
        assert rows.pop(name) == [
            kinds[kind][part][f"best_of_{best}"]["money"] for kind in ("jumpy", "slow")]
    assert not rows


def test_the_dates_are_the_ones_the_question_names():
    results = json.loads(RESULTS.read_text("utf-8"))
    parts = results["numbers"]["parts"]
    assert (results["meta"]["first_day"], results["meta"]["n"]) == ("2017-08-22", 3416)
    assert parts["searched"]["last_day"] == "2022-04-25"
    assert parts["after"]["first_day"] == "2022-04-26"
    assert parts["searched"]["days"] == parts["after"]["days"] == 1708
