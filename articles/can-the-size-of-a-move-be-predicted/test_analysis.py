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


# ---- the rule, on numbers made up here --------------------------------------


@pytest.mark.parametrize("right, line", [
    (0.60, 1), (0.71, 1), (0.599, 2), (0.521, 2), (0.52, 3), (0.40, 3),
])
def test_the_answer_is_the_line_of_the_table_that_fits(analysis, right, line):
    assert analysis.answer(right, 0.52)["line"] == line


def made_up(analysis, days=700, seed=1):
    return analysis.numpy.random.default_rng(seed).normal(0, 0.03, days)


def test_a_call_is_what_the_days_before_it_say(analysis):
    """Worked out one day at a time, as somebody living through it would."""
    numpy = analysis.numpy
    changes = made_up(analysis)
    sizes = numpy.abs(changes)
    size, usual = analysis.judged(sizes)
    calls = {days: analysis.says_large(sizes, days) for days in (1, 14, 56)}
    up = analysis.says_up(changes)
    assert len(size) == len(usual) == len(up) == 700 - 364
    for at, day in enumerate(range(364, 700)):
        past = sizes[:day]
        assert size[at] == sizes[day]
        assert usual[at] == numpy.median(past[-364:])
        for days, said in calls.items():
            assert said[at] == (numpy.median(past[-days:]) > numpy.median(past[-364:]))
        assert up[at] == (changes[:day][-14:].sum() > 0)


def test_no_call_knows_the_day_it_is_about(analysis):
    numpy = analysis.numpy
    changes = made_up(analysis)
    other = changes.copy()
    other[600:] = 5.0
    for says in (lambda moves: analysis.says_large(numpy.abs(moves)), analysis.says_up):
        # The call for day 600 is the last one made before anything differs.
        assert (says(changes)[:601 - 364] == says(other)[:601 - 364]).all()
        assert not (says(changes) == says(other)).all()


def test_the_score_counts_and_the_bar_is_passed_one_time_in_twenty(analysis):
    numpy = analysis.numpy
    happened = numpy.asarray([True] * 1600 + [False] * 1457)
    found = analysis.score(numpy.ones(3057, dtype=bool), happened)
    assert found["right"] == found["commoner"] == 1600 / 3057
    guesses = numpy.random.default_rng(2).binomial(3057, 1600 / 3057, 20_000) / 3057
    assert numpy.mean(guesses > found["bar"]) == pytest.approx(0.05, abs=0.01)


def test_the_sizes_and_the_wild_days_are_counted_apart(analysis):
    numpy = analysis.numpy
    said = numpy.asarray([True, True, True, False, False, False])
    times = numpy.asarray([2.0, 4.0, 1.0, 0.5, 3.5, 0.2])
    assert analysis.how_much_larger(said, times) == {"large": 2.0, "small": 0.5, "ratio": 4.0}
    assert analysis.wild_days(said, times) == pytest.approx({
        "days": 2, "called": 0.5, "all_called": 0.5, "after_large": 1 / 3, "after_small": 1 / 3})


def test_the_rule_and_the_calendar_are_compared_where_they_differ(analysis):
    numpy = analysis.numpy
    said = numpy.asarray([True, True, False, False, True, False])
    weekday = numpy.asarray([True, True, True, False, False, False])
    large = numpy.asarray([True, False, False, False, True, True])
    found = analysis.beside_the_calendar(said, weekday, large)
    assert found["large"]["weekdays"] == {
        "days": 3, "of_all": 1 / 3, "after_large": 0.5, "after_small": 0.0}
    assert found["large"]["weekends"] == {
        "days": 3, "of_all": 2 / 3, "after_large": 1.0, "after_small": 0.5}
    assert found["large"]["every_day"] == {
        "days": 6, "of_all": 0.5, "after_large": 2 / 3, "after_small": 1 / 3}
    # They differ on the third and the fifth day, and the rule is right on both.
    assert found["apart"] == {"days": 2, "rule_right": 2, "p": 0.5}
    assert (found["agree"]["days"], found["agree"]["right"]) == (4, 0.5)
    half = analysis.one_half(slice(3, None), said, weekday, large)
    assert (half["days"], half["right"], half["calendar"]) == (3, 2 / 3, 1 / 3)
    assert half["apart"] == {"days": 1, "rule_right": 1, "p": 1.0}


def test_the_two_halves_add_up_to_all_the_days():
    numbers = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    halves = numbers["halves"].values()
    for name in ("days", "rule_right"):
        assert sum(half["apart"][name] for half in halves) == (
            numbers["beside_calendar"]["apart"][name])
    assert sum(half["calendar"] * half["days"] for half in halves) / numbers["rule"]["days"] == (
        pytest.approx(numbers["rivals"]["calendar"]["right"]))


def test_wild_stretches_are_seen_and_plain_noise_is_not(analysis):
    numpy = analysis.numpy
    noise = numpy.abs(made_up(analysis, 3421))
    stretches = noise * numpy.where(numpy.arange(3421) // 60 % 2, 3, 1)
    right = {}
    for name, sizes in (("noise", noise), ("stretches", stretches)):
        size, usual = analysis.judged(sizes)
        right[name] = analysis.score(analysis.says_large(sizes), size > usual)["right"]
    assert right["noise"] == pytest.approx(0.5, abs=0.03)
    assert right["stretches"] > analysis.ENOUGH


def test_the_days_are_the_ones_the_question_names():
    results = json.loads(RESULTS.read_text("utf-8"))
    numbers = results["numbers"]
    assert (results["meta"]["first_day"], results["meta"]["n"]) == ("2017-08-17", 3422)
    assert (numbers["first_day"], numbers["rule"]["days"]) == ("2018-08-17", 3057)
    assert sum(half["days"] for half in numbers["halves"].values()) == 3057
    assert sum(year["days"] for year in numbers["years"].values()) == 3057


def test_the_figure_draws_the_shares_the_text_cites():
    results = json.loads(RESULTS.read_text("utf-8"))
    large = results["numbers"]["beside_calendar"]["large"]
    assert [label for label, _ in results["charts"]["calls"]["groups"]] == [
        "All days", "Weekdays", "Weekends"]
    for (_, values), name in zip(results["charts"]["calls"]["groups"],
                                 ("every_day", "weekdays", "weekends")):
        assert values == [100 * large[name]["after_large"], 100 * large[name]["after_small"]]
