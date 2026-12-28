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


@pytest.mark.parametrize("change, low, high, line", [
    (0.5, 0.3, 0.9, 1),
    (0.8, 0.7, 0.95, 1),
    (2.0, 1.1, 3.0, 2),
    (1.25, 1.1, 1.4, 2),
    (0.9, 0.85, 0.95, 3),
    (1.1, 1.05, 1.15, 3),
    (1.0, 0.8, 1.25, 4),
    (0.6, 0.3, 1.0, 5),
    (1.0, 0.5, 2.0, 5),
])
def test_the_answer_is_the_line_of_the_table_that_fits(analysis, change, low, high, line):
    assert analysis.answer(change, low, high)["line"] == line


def test_a_steady_halving_is_found_as_a_half(analysis):
    numpy = analysis.numpy
    years = numpy.arange(9)
    medians = 0.02 * 0.5 ** (years / 8) * numpy.exp([0.01, -0.01, 0, 0.01, 0, -0.01, 0, 0.01, -0.01])
    found = analysis.times(medians, years)
    assert found["times"] == pytest.approx(0.5, rel=0.02)
    assert found["low"] < found["times"] < found["high"] < 1


def test_leaving_a_year_out_still_measures_all_eight_steps(analysis):
    """Without the first or the last year the line is shorter, and the figure is not."""
    numpy = analysis.numpy
    years = numpy.arange(9)
    noise = numpy.exp([0.01, -0.01, 0, 0.01, 0, -0.01, 0, 0.01, -0.01])
    found = analysis.without_one(0.02 * 0.5 ** (years / 8) * noise, years, list("abcdefghi"))
    assert found["most_less"] == pytest.approx(0.5, rel=0.03)
    assert found["least_less"] == pytest.approx(0.5, rel=0.03)
    assert (found["calmer"], found["undecided"]) == (9, 0)


def test_a_change_belongs_to_the_day_it_ends_on(analysis):
    """A fall on the first day of the second year is the second year's."""
    from datetime import date, timedelta
    first = date.fromisoformat(analysis.FIRST_DAY) - timedelta(days=1)
    rows = []
    for k in range(2 * analysis.YEAR + 1):
        close = 100.0 if k <= analysis.YEAR else 50.0
        rows.append({"timestamp": (first + timedelta(days=k)).isoformat(),
                     "close": close, "high": close * 2, "low": close})
    size = analysis.sizes(rows)
    assert size["change"][0].max() == 0
    assert size["change"][1][0] == pytest.approx(analysis.numpy.log(2))
    assert size["range"] == pytest.approx(analysis.numpy.log(2))


def test_the_years_are_whole_weeks_named_for_the_calendar_year(analysis):
    from datetime import date
    years = json.loads(RESULTS.read_text("utf-8"))["numbers"]["years"]
    assert list(years) == [str(year) for year in range(2018, 2027)]
    for year in years.values():
        first, last = (date.fromisoformat(year[key]) for key in ("first_day", "last_day"))
        assert first.weekday() == 0 and (last - first).days == analysis.YEAR - 1


def test_the_figure_draws_the_medians_the_text_cites(analysis):
    results = json.loads(RESULTS.read_text("utf-8"))
    years, drawn = results["numbers"]["years"], results["charts"]["years"]
    assert drawn["groups"] == [[name, year["median"]] for name, year in years.items()]
    # The line and the main figure are one statement.
    assert drawn["line"][-1] / drawn["line"][0] == pytest.approx(
        results["numbers"]["change"]["times"])
