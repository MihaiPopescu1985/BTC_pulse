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
    (0.1, -0.1, 0.3, (0.1, 0.1), 1),
    (0.3, -0.1, 0.7, (0.3, 0.3), 2),
    (0.1, 0.05, 0.15, (0.1, 0.1), 3),
    (-0.1, -0.15, -0.05, (0.1, 0.1), 3),
    (0.3, 0.2, 0.4, (0.6, -0.1), 4),
    (0.3, 0.2, 0.4, (0.6, 0.0), 4),
    (0.2, 0.1, 0.3, (0.2, 0.2), 5),
    (-0.2, -0.3, -0.1, (-0.2, -0.2), 6),
])
def test_the_answer_is_the_line_of_the_table_that_fits(analysis, r, low, high, halves, line):
    assert analysis.answer(r, low, high, halves)["line"] == line


def test_the_slope_of_one_driver_is_the_correlation(analysis):
    numpy = analysis.numpy
    random = numpy.random.default_rng(1)
    one = random.normal(size=300)
    other = one + random.normal(size=300)
    [alone] = analysis.rank_slopes(other, one)
    assert alone["slope"] == pytest.approx(analysis.correlation(one, other))
    assert alone["low"] < alone["slope"] < alone["high"]


def test_a_cheap_week_is_one_that_is_cheap_for_the_year_before_it(analysis):
    numpy = analysis.numpy
    fee = numpy.concatenate([numpy.arange(52.0), [-1.0, 99.0, 25.5]])
    splitting = numpy.concatenate([numpy.ones(52), [-1.0, 1.0, -1.0]])
    counts = analysis.cheap_and_expensive(fee, splitting)
    assert counts["cheap"] == {"weeks": 1, "merging": 1, "share": 1.0}
    assert counts["expensive"] == {"weeks": 1, "merging": 0, "share": 0.0}
    assert counts["all"]["weeks"] == 3


def test_the_figure_draws_the_counts_the_text_cites(analysis):
    results = json.loads(RESULTS.read_text("utf-8"))
    counts = results["numbers"]["counts"]
    assert results["charts"]["shares"]["groups"] == [
        ["Cheap weeks", counts["cheap"]["merging"], counts["cheap"]["weeks"]],
        ["All weeks", counts["all"]["merging"], counts["all"]["weeks"]],
        ["Expensive weeks", counts["expensive"]["merging"], counts["expensive"]["weeks"]],
    ]
