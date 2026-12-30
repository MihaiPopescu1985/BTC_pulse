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


@pytest.mark.parametrize("r, low, high, halves, line", [
    (0.8, 0.7, 0.9, (0.7, 1.1), 1),
    (0.8, 0.7, 0.9, (0.7, 1.0), 1),
    (0.8, 0.7, 0.9, (0.7, 0.9), 2),
    (0.9, 0.85, 0.95, (0.9, 0.9), 2),
    (0.95, 0.92, 0.98, (0.9, 0.99), 3),
    (1.2, 1.1, 1.3, (1.1, 1.3), 4),
    (1.05, 1.01, 1.09, (1.1, 1.01), 5),
    (1.0, 0.95, 1.05, (0.9, 1.1), 6),
    (0.95, 0.91, 1.0, (0.9, 0.99), 6),
    (0.9, 0.7, 1.1, (0.9, 0.9), 7),
])
def test_a_result_is_the_line_of_the_table_that_fits(analysis, r, low, high, halves, line):
    assert analysis.result(r, low, high, halves)["line"] == line


@pytest.mark.parametrize("quieter, answer", [(4, "yes"), (3, "partly"), (1, "partly"), (0, "no")])
def test_yes_needs_every_measure(analysis, quieter, answer):
    assert analysis.answer(["quieter"] * quieter + ["busier"] * (4 - quieter)) == answer


def made_up(analysis, weekend: float, weeks: int = 200):
    """Weeks that grow, with noise, and with weekends of a known size."""
    numpy = analysis.numpy
    random = numpy.random.default_rng(1)
    noise = random.normal(0, 0.05, size=(weeks, 7))
    size = numpy.log([1, 1, 1, 1, 1, weekend, weekend])
    return noise + size + numpy.linspace(0, 3, weeks)[:, None]


def test_a_weekend_of_a_known_size_is_found_through_growth(analysis):
    found = analysis.ratio(made_up(analysis, 0.7))
    assert found["low"] < 0.7 < found["high"]
    assert found["ratio"] == pytest.approx(0.7, abs=0.02)


def test_days_that_are_the_same_are_not_put_apart(analysis):
    days = analysis.days_in_order(made_up(analysis, 0.7))
    assert set(days["order"][-2:]) == {"saturday", "sunday"}
    assert days["pairs"] == 21
    # Five weekdays against two weekend days, and nothing else.
    assert days["pairs_apart"] == 10
    assert len(days["neighbours_alike"]) == 5


def test_weeks_that_do_not_start_on_monday_are_refused(analysis):
    rows = [{"date": f"2026-12-{day:02d}", "amount": 1.0} for day in range(1, 8)]
    with pytest.raises(analysis.DataProblem):
        analysis.by_week(rows, "amount")


def test_a_week_belongs_to_the_year_of_its_monday(analysis):
    numpy = analysis.numpy
    # Ten weeks each, because a range allows for weeks eight apart.
    weeks = numpy.log([[1.0] * 5 + [0.5] * 2] * 10 + [[1.0] * 5 + [2.0] * 2] * 10)
    years = analysis.by_year(weeks, ["2024-12-30"] * 10 + ["2025-01-06"] * 10)
    assert {year: one["ratio"] for year, one in years.items()} == {
        "2024": pytest.approx(0.5), "2025": pytest.approx(2.0)}


def test_the_figure_draws_the_days_the_results_hold(analysis):
    results = json.loads(RESULTS.read_text("utf-8"))
    groups = dict(results["charts"]["weekdays"]["groups"])
    levels = results["numbers"]["measures"]["fee_rate"]["days"]["levels"]
    assert groups["Fee rate"] == [
        pytest.approx(100 * (levels[day] - 1)) for day in analysis.DAYS]
    assert len(groups) == 4


@pytest.mark.parametrize("measure, name", [
    ("amount", "Bitcoin moved"), ("fee_rate", "Fee rate"),
    ("distance", "Price distance"), ("transactions", "Transactions"),
])
def test_the_order_in_the_text_is_the_one_in_the_results(measure, name):
    """The days are words, so no citation holds them to the results."""
    days = json.loads(RESULTS.read_text("utf-8"))["numbers"]["measures"][measure]["days"]
    order, alike = days["order"], days["neighbours_alike"]
    written = order[0][:3].title()
    for one, other in zip(order, order[1:]):
        written += (" = " if [one, other] in alike else " > ") + other[:3].title()
    assert f"| {name} | {written} |" in (HERE / "article.md").read_text("utf-8")
