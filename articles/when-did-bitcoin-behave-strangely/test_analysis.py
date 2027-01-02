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
from datetime import date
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


@pytest.mark.parametrize("p, count, line", [
    (0.05, 25, 1), (0.049, 9, 2), (0.049, 8, 3), (0.9, 1, 1)])
def test_the_answer_is_the_first_line_that_fits(analysis, p, count, line):
    assert analysis.answer({"p": p, "matched": count})["line"] == line


def test_days_close_together_are_one_moment(analysis):
    strange = analysis.numpy.zeros(100)
    strange[[20, 34, 35, 60]] = 9, 8, 7, 6
    # Fourteen days away belongs to the moment, fifteen days away does not.
    assert analysis.moments(strange, 3) == [20, 35, 60]


def test_a_match_is_at_most_three_days_away(analysis):
    assert analysis.matched([10, 50, 99], [13, 54, 1], 100) == [True, False, True]


def test_the_moves_in_time_are_every_one_that_is_allowed(analysis):
    found = analysis.together([100, 200], [100, 200], 400)
    assert (found["matched"], found["moves"]) == (2, 400 - 2 * 60 + 1)
    # Moved by 97 to 103 days, or by 297 to 303, one of the two still matches.
    assert found["luck"] == pytest.approx(14 / 281) and found["p"] == pytest.approx(1 / 282)


def made_up(analysis, shared):
    """Nine years of quiet days, with pushes that reach both sides or only one."""
    numpy, random = analysis.numpy, analysis.numpy.random.default_rng(5)
    days = analysis.pandas.date_range("2017-08-17", "2026-12-30").strftime("%Y-%m-%d")
    values = random.normal(size=(len(days), 6))
    where = 200 + 30 * random.permutation(100)[:50]
    values[where[:25], :2] += 30
    values[where[:25] if shared else where[25:], 2:] += 30
    return analysis.pandas.DataFrame(values, index=days, columns=analysis.MEASURES), where


@pytest.mark.parametrize("shared, name, count", [(True, "together", 25), (False, "apart", 0)])
def test_moments_that_were_put_in_are_found(analysis, shared, name, count):
    values, where = made_up(analysis, shared)
    held = analysis.measure(values)
    assert held["days"] == {"n": 3241, "first": "2018-02-15", "last": "2026-12-30"}
    assert {one["day"] for one in held["moments"]["market"]} == set(values.index[where[:25]])
    assert held["found"]["answer"]["name"] == name and held["found"]["matched"] == count


def test_a_day_is_compared_only_with_the_days_before_it(analysis):
    values, _ = made_up(analysis, True)
    whole, cut = analysis.unusual(values), analysis.unusual(values.iloc[:1000])
    assert whole.loc[cut.index].equals(cut)


def test_the_ordinary_days_keep_to_their_rules(analysis):
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    away = analysis.unusual(analysis.measures())
    day = analysis.date.fromisoformat
    strange = [one["day"] for side in held["moments"].values() for one in side]
    assert [one["for"] for one in held["ordinary"]] == sorted(strange)
    drawn = [one["day"] for one in held["ordinary"] if one["day"]]
    for one in held["ordinary"]:
        if one["day"]:
            assert one["day"][:4] == one["for"][:4]
            assert day(one["day"]).weekday() == day(one["for"]).weekday()
    for at, one in enumerate(drawn):
        assert all(abs((day(one) - day(other)).days) >= 15 for other in strange + drawn[:at])
    for names in analysis.SIDES.values():
        far = analysis.pandas.Series(analysis.strangeness(away[list(names)]), index=away.index)
        assert (far[drawn] <= far.median()).all()
    assert held["search_list"] == sorted(set(strange + drawn))


def test_what_the_text_says_in_words_is_in_the_results():
    """No citation holds these sentences to the figures, so this does."""
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    text = (HERE / "article.md").read_text("utf-8")
    assert held["found"]["answer"]["name"] == "apart"
    assert held["found"]["matched"] == 1 and 1 < held["found"]["luck"] < 2
    market, chain = held["moments"]["market"], held["moments"]["chain"]
    assert [at for at, one in enumerate(market) if one["matched"]] == [2]
    assert [at for at, one in enumerate(chain) if one["matched"]] == [14]
    assert market[2]["day"][:7] == chain[14]["day"][:7] == "2026-12"
    assert {(one["furthest"], one["direction"]) for one in market} == {("range", "more")}
    words = {("fee_rate", "less"): "low fees", ("fee_rate", "more"): "high fees",
             ("merged", "more"): "merging", ("transactions", "less"): "few payments",
             ("moved", "more"): "much moved"}
    for at, one in enumerate(chain):
        assert (f"| `#numbers.moments.market.{at}.day date` | "
                f"`#numbers.moments.chain.{at}.day date` | "
                f"{words[one['furthest'], one['direction']]} |") in text
    assert all(one["p"] > 0.3 for one in held["other_choices"].values())

    reviewed = held["after_the_review"]
    assert reviewed["range_as_a_ratio"]["p"] > 0.3
    assert len(reviewed["without_ordinary"]) == 5 and held["ordinary_found"] == 45
    assert held["years"]["chain"]["2024"] == 0
    low = [one["day"] for one in chain if (one["furthest"], one["direction"]) == ("fee_rate", "less")]
    assert min(low) == reviewed["low_fees"]["first"] and len(low) == 5


def test_the_dates_that_are_given_away_are_all_strange():
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    ordinary = {one["day"] for one in held["ordinary"]}
    days = [date.fromisoformat(one) for one in held["search_list"]]
    close = {str(one) for one in days for two in days if 0 < abs((one - two).days) < 15}
    assert len(close) == held["after_the_review"]["told_by_dates_alone"] and not close & ordinary
