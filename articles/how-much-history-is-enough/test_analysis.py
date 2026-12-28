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


def means(analysis, *points):
    return analysis.numpy.asarray(points) / 100


@pytest.mark.parametrize("points, length", [
    ((30, 16, 10, 8, 6, 5.5, 5), "364"),
    # A shorter one that luck made better does not matter; only longer ones count.
    ((30, 16, 5, 8, 6, 5.5, 5), "91"),
    # Old days that hurt do not make a short history worse.
    ((30, 16, 12, 9, 8, 9, 14), "182"),
    ((30, 25, 20, 16, 13, 10, 7), "everything"),
])
def test_enough_is_the_shortest_no_longer_one_beats_by_much(analysis, points, length):
    assert list(analysis.LENGTHS)[analysis.enough(means(analysis, *points))] == length


@pytest.mark.parametrize("full, other, line", [
    ((30, 20, 15, 13, 12, 12, 12), (30, 20, 15, 13, 12, 12, 11), 1),
    # Too bad in the full calculation, and not without one group.
    ((30, 20, 15, 13, 12, 12, 12), (30, 20, 15, 13, 12, 12, 9), 2),
    # Two steps away without one group.
    ((30, 16, 10, 8, 6, 5.5, 5), (30, 16, 6, 6, 6, 5.5, 5), 2),
    ((30, 25, 20, 16, 13, 10, 7), (30, 25, 20, 16, 13, 10, 7), 3),
    # One step away is still the answer.
    ((30, 16, 10, 8, 6, 5.5, 5), (30, 16, 10, 7, 6, 5.5, 5), 4),
])
def test_the_answer_is_the_line_of_the_table_that_fits(analysis, full, other, line):
    without = [means(analysis, *full)] * 5 + [means(analysis, *other)]
    assert analysis.answer(means(analysis, *full), without)["line"] == line


def test_no_history_holds_a_day_it_is_compared_with(analysis):
    days = analysis.numpy.arange(3419)
    first = analysis.starts(len(days))
    assert len(first) == 78 and first[-1] + analysis.YEAR == len(days)
    for start in first:
        for length in analysis.LENGTHS.values():
            before = analysis.history(days, start, length)
            assert before[-1] == start - 1
            assert len(before) == (length or start)


def test_a_history_that_does_not_fit_is_refused(analysis):
    with pytest.raises(analysis.DataProblem):
        analysis.history(analysis.numpy.arange(100), 20, 28)


def test_the_gap_is_the_share_of_days_on_the_wrong_side(analysis):
    numpy = analysis.numpy
    calm, wild = numpy.arange(10.0), numpy.arange(10.0)
    assert analysis.gap(calm, wild) == 0
    wild[:3] = -100
    calm[:3] = 0.5
    assert analysis.gap(calm, wild) == pytest.approx(0.3)


def test_each_group_is_left_out_once(analysis):
    numpy = analysis.numpy
    measured = numpy.repeat(numpy.arange(6.0), 13).reshape(-1, 1)
    assert [float(m[0]) for m in analysis.left_out(measured)] == pytest.approx(
        [3.0, 2.8, 2.6, 2.4, 2.2, 2.0])


def test_the_dates_are_the_ones_the_rules_name(analysis):
    numbers = json.loads(RESULTS.read_text("utf-8"))
    assert numbers["meta"]["first_day"] == "2017-08-18"
    started = numbers["numbers"]["starts"]
    assert (started["first"], started["last"]) == ("2020-02-03", "2025-12-29")
    assert (started["count"], started["least_history"]) == (78, 899)


def test_the_boxes_of_the_growing_picture_hold_every_day(analysis):
    for picture in json.loads(RESULTS.read_text("utf-8"))["numbers"]["growing"].values():
        assert sum(v for k, v in picture.items() if k != "days") == pytest.approx(1)


def test_a_stricter_limit_asks_for_no_less_history(analysis):
    found = [analysis.enough(means(analysis, 30, 16, 12.4, 11, 9.9, 8.8, 8.5), worth)
             for worth in (0.01, 0.02, 0.03)]
    assert [list(analysis.LENGTHS)[k] for k in found] == ["728", "364", "182"]


def test_the_rule_gives_the_same_length_when_nothing_changes(analysis):
    """The article warns of it, so it has to stay true of the results."""
    numbers = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    assert numbers["enough"] == numbers["luck"]["enough"] == "364"


def test_no_group_alone_gives_the_answer(analysis):
    """The article counts them in words: two, three and one."""
    groups = json.loads(RESULTS.read_text("utf-8"))["numbers"]["groups"]
    found = [group["enough"] for group in groups]
    assert [found.count(name) for name in ("182", "364", "728", "everything")] == [2, 0, 3, 1]


def test_the_figure_draws_the_gaps_the_text_cites(analysis):
    results = json.loads(RESULTS.read_text("utf-8"))
    numbers, drawn = results["numbers"], results["charts"]["lengths"]
    cited = numbers["points"]
    for name, (_, share), by_luck in zip(
            analysis.LENGTHS, drawn["groups"], drawn["line"], strict=True):
        assert cited["gaps"][name] == pytest.approx(100 * share)
        assert cited["luck"][name] == pytest.approx(100 * by_luck)
