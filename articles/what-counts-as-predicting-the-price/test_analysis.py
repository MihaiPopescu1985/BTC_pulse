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


@pytest.mark.parametrize("needed, line", [
    ([50] * 8 + [70], 1),
    ([71] * 9, 2),
    ([50] * 8 + [71], 3),
])
def test_the_answer_is_the_line_of_the_table_that_fits(analysis, needed, line):
    assert analysis.answer(needed)["line"] == line


def test_each_kind_is_right_as_often_as_it_is_asked_to_be(analysis):
    moves = analysis.numpy.asarray([0.01, -0.5, 0.03, -0.02, 0.1])
    for lean in analysis.KINDS.values():
        assert analysis.chances(moves, 70, lean).mean() == pytest.approx(0.7)
    better_on_large = analysis.chances(moves, 70, 0.2)
    assert better_on_large[1] == pytest.approx(0.9), "the largest move, whatever its sign"
    assert better_on_large[0] == pytest.approx(0.5)


def test_a_predictor_holds_after_up_and_pays_for_every_trade(analysis):
    numpy = analysis.numpy
    moves = numpy.asarray([0.1, -0.2, 0.3, 0.4])
    right = numpy.asarray([[True, True, True, True], [False] * 4, [True, False, True, True]])
    gain, trades = analysis.earned(moves, right)
    # Always right, always wrong, and one that held throughout, as the rival does.
    assert gain == pytest.approx([0.8, -0.2, 0.6])
    assert trades.tolist() == [3, 2, 1]


def test_periods_do_not_overlap_and_leave_no_day_out(analysis):
    days = analysis.numpy.arange(analysis.DAYS, dtype=float)
    for ahead in analysis.AHEAD:
        moves = analysis.periods(days, ahead)
        assert len(moves) * ahead == analysis.DAYS
        assert moves.sum() == days.sum()
    assert analysis.periods(days, 7, 3)[0] == sum(range(3, 10))


def test_the_needed_share_is_the_first_at_which_nearly_all_are_ahead(analysis):
    moves = analysis.numpy.random.default_rng(1).normal(0.001, 0.03, 500)
    ahead = analysis.crowd(moves, "even", [1], size=1_000)
    share = analysis.needed_share(ahead)
    assert 50 < share < 100
    assert ahead(share) >= analysis.MOST > ahead(share - 1)


def test_the_dates_and_the_periods_are_the_ones_the_question_names():
    results = json.loads(RESULTS.read_text("utf-8"))
    assert (results["meta"]["first_day"], results["meta"]["n"]) == ("2017-08-22", 3416)
    counted = {name: one["periods"] for name, one in results["numbers"]["luck"].items()}
    assert counted == {"days_1": 3416, "days_7": 488, "days_28": 122}


def test_the_figure_draws_the_shares_the_text_cites():
    results = json.loads(RESULTS.read_text("utf-8"))
    needed = results["numbers"]["needed"]
    assert results["charts"]["needed"]["groups"] == [
        [name, [needed[key][kind] for kind in ("large", "even", "small")]]
        for name, key in (("1 day", "days_1"), ("7 days", "days_7"), ("28 days", "days_28"))
    ]
