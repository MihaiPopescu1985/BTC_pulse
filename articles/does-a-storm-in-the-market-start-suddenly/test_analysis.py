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


@pytest.mark.parametrize("median, parts, p, low, high, storms, line", [
    (10, (1, 20), 0.049, 5, 15, 20, 1),
    (10, (1, 20), 0.049, 5, 15, 19, 4),
    (10, (-1, 20), 0.01, 5, 15, 40, 4),
    (10, (1, 20), 0.05, 5, 15, 40, 4),
    (-10, (-1, -20), 0.01, -15, -5, 40, 2),
    (9.9, (5, 12), 0.001, 8, 9.99, 40, 3),
    (9.9, (5, 12), 0.001, 8, 10, 40, 4),
    (0, (1, -1), 0.9, -9.9, 9.9, 40, 3)])
def test_the_answer_is_the_first_line_that_fits(analysis, median, parts, p, low, high, storms, line):
    found = {"median": median, "p": p, "low": low, "high": high, "storms": storms,
             "earlier": {"median": parts[0]}, "later": {"median": parts[1]}}
    assert analysis.answer(found)["line"] == line


def series(analysis, values):
    days = analysis.pandas.date_range("2020-01-01", periods=len(values)).strftime("%Y-%m-%d")
    return analysis.pandas.Series([float(one) for one in values], index=days)


def test_a_peak_is_the_strongest_of_the_days_around_it(analysis):
    days = [50] * 60
    days[5], days[20], days[30], days[45] = 99, 95, 94, 89
    # Too near the start, a peak, ten days from a stronger one, too weak.
    assert analysis.peaks(series(analysis, days)) == [20]
    days[30], days[31], days[45] = 50, 90, 90
    assert analysis.peaks(series(analysis, days)) == [20, 31, 45]
    days[20], days[25], days[31] = 95, 95, 50
    assert analysis.peaks(series(analysis, days)) == [20, 45]


def test_the_difference_is_the_week_after_less_the_week_before(analysis):
    days = [50] * 12 + [10] + [20] * 7 + [99] + [60] * 7 + [0] * 12
    assert analysis.differences(series(analysis, days), [20]).tolist() == [40]


def test_a_storm_lasts_while_it_is_halfway_or_more(analysis):
    average = [50.0] * 19 + [80.0, 70.0, 90.0, 75.0, 70.0, 69.0] + [75.0] * 18
    assert analysis.lasts(average) == {"halfway": 70, "before": 2, "after": 2}


def test_turning_time_round_turns_the_difference_round(analysis):
    """The strength and the peaks treat the days before and after alike."""
    random = analysis.numpy.random.default_rng(1)
    noise = analysis.pandas.DataFrame(random.normal(size=(1407, 2))).rolling(3).mean().fillna(0)
    noise.index = [f"{day:04d}" for day in range(1407)]
    turned = noise.iloc[::-1].set_axis(noise.index)
    one, other = analysis.strengths(noise), analysis.strengths(turned)
    assert one.to_numpy() == pytest.approx(other.to_numpy()[::-1])
    first = analysis.differences(one, analysis.peaks(one))
    assert len(first) > 10
    assert first == pytest.approx(-analysis.differences(other, analysis.peaks(other))[::-1])


@pytest.mark.parametrize("backwards, line", [(False, 1), (True, 2)])
def test_a_direction_that_was_put_in_is_found(analysis, backwards, line):
    numpy, random = analysis.numpy, analysis.numpy.random.default_rng(3)
    days = analysis.pandas.date_range("2017-08-17", "2026-12-30").strftime("%Y-%m-%d")
    hits = (random.random(len(days)) < 1 / 40) * 4.0
    storm = numpy.convolve(hits, numpy.exp(-numpy.arange(60) / 8))[:len(days)]
    values = storm[:, None] + random.normal(size=(len(days), 2)) * 0.5
    values = values[::-1] if backwards else values
    strength = analysis.strengths(analysis.pandas.DataFrame(values, index=days))
    assert (len(strength), strength.index[0], strength.index[-1]) == (3339, "2017-09-28", "2026-11-18")
    assert analysis.judged(strength)["answer"]["line"] == line


def test_what_the_text_says_in_words_is_in_the_results():
    """No citation holds these sentences to the figures, so this does."""
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    found, average = held["found"], held["average"]["days"]
    assert found["answer"]["name"] == "undecided"
    # The only condition that is not met is the size.
    assert 0 < found["low"] and found["median"] < held["limits"]["matters"] < found["high"]
    assert min(found["earlier"]["median"], found["later"]["median"]) > 0 and found["p"] < 0.05
    assert found["after_is_stronger"] == pytest.approx(2 / 3)

    peak = (len(average) - 1) // 2
    before, after = (held["after_the_review"][side] for side in ("day_before", "day_after"))
    assert 0 < after["median"] - before["median"] < 5 and before["halfway_or_more"] > 0.5
    assert max(average[:peak - 4]) < 52 < min(average[peak - 4:peak])
    # A little higher for six days, and ordinary from the seventh on.
    assert min(average[peak + 1:peak + 7]) > 55 > max(average[peak + 7:])

    others = held["other_choices"]
    assert {name for name, one in others.items() if one["answer"]["line"] == 1} == {"from_95"}
    assert all(one["median"] > 0 for one in others.values())
    assert all(one["answer"]["line"] == 4 for name, one in others.items() if name != "from_95")
    assert {name for name, one in others.items() if one["median"] > found["median"]} == {"from_95"}
    assert (held["lasts"]["before"], held["lasts"]["after"]) == (0, 1)
