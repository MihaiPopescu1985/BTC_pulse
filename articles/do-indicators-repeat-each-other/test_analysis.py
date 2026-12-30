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
import re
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


@pytest.mark.parametrize("figure, name", [
    (0.9, "the same story"), (0.8999, "close"), (0.7, "close"), (0.6999, "different")])
def test_the_limits_are_the_ones_written_down(analysis, figure, name):
    assert analysis.called(figure) == name


@pytest.mark.parametrize("figure, score, line", [
    (0.9, 0.99, 1), (0.89, 0.81, 2), (0.89, 0.8, 3), (0.1, 0.9, 2), (0.69, 0.8, 4)])
def test_an_older_series_gets_the_first_line_that_fits(analysis, figure, score, line):
    assert analysis.result_of_older(figure, score)["line"] == line


def test_the_answer_is_the_first_line_that_fits(analysis):
    assert analysis.answer(["different", "the same story"], [0.1]) == "yes"
    assert analysis.answer(["different", "close"], [0.81]) == "yes"
    assert analysis.answer(["different", "close"], [0.1]) == "no, but some are close"
    assert analysis.answer(["different"], [0.1]) == "no"


def test_two_series_are_as_alike_as_in_their_worse_half(analysis):
    noise = analysis.numpy.random.default_rng(1).normal(size=(2, 1001))
    other = noise[0].copy()
    assert analysis.alike(noise[0], -other)["lowest"] == pytest.approx(1)
    other[500:] = noise[1][500:]
    found = analysis.alike(noise[0], other)
    assert found["first_half"] == pytest.approx(1)
    assert found["lowest"] == abs(found["second_half"]) < 0.2


def test_the_halves_hold_every_day_once(analysis):
    first, second = analysis.halves(2693)
    assert (first.stop - first.start, 2693 - second.start) == (1346, 1347)
    assert first.stop == second.start


def test_what_two_others_give_can_be_made_from_them(analysis):
    noise = analysis.numpy.random.default_rng(1).normal(size=(1000, 3))
    assert analysis.made_from(noise[:, 0] - 2 * noise[:, 1], noise) == pytest.approx(1)
    assert analysis.made_from(noise[:, 0], noise[:, 1:]) < 0.05


def test_a_share_uses_the_year_before_and_nothing_later(analysis):
    values = analysis.pandas.Series(range(400), index=[str(day) for day in range(400)], dtype=float)
    assert (analysis.shares(values, "365") == 100).all()
    with pytest.raises(analysis.DataProblem):
        analysis.shares(values, "364")
    later = values.copy()
    later.iloc[380:] = -1
    assert (analysis.shares(later, "365")[:15] == 100).all()


def test_every_series_is_judged_once_and_exists(analysis):
    older = [name for names in analysis.OLDER.values() for name in names]
    assert len(analysis.TWENTY) == 20 and len(older) == len(set(older)) == 55
    assert not set(older) & set(analysis.TWENTY)
    values = analysis.all_series(analysis.published())
    judged = values.loc[analysis.FIRST_JUDGED:, [*analysis.TWENTY, *analysis.DRAWN, *older]]
    # The one that begins later is whole by the day it is judged from, less a year.
    assert not judged.drop(columns=list(analysis.LATER)).isna().any().any()


def test_the_series_are_what_they_say(analysis):
    # A long, very slow rise fills the longest window, and then the days asked about.
    closes = [100 - 1e-6 * day ** 2 for day in range(-800, 0)]
    closes += [100.0, 110.0, 100.0, 110.0, 121.0, 121.0, 110.0]
    rows = [{"open": 100.0, "high": 130.0, "low": 90.0, "close": close, "volume": 1.0}
            for close in closes]
    found = analysis.price_series(rows)
    assert found["day_range"][-1] == pytest.approx(100 * 40 / 90)
    assert found["upper_wick_ratio"][-1] == pytest.approx(20 / 40)
    assert found["lower_wick_ratio"][-1] == pytest.approx(10 / 40)
    assert found["from_high_365"][-1] == pytest.approx(100 * (110 / 130 - 1))
    # Up, down, up, up, no change, down.
    assert found["run_length"][-5:].tolist() == [-1, 1, 2, 0, -1]
    assert found["switch_rate_49"][-1] == pytest.approx(3 / 49)
    # Three rises and two falls, all by the same step.
    assert found["falls_share_21"][-1] == pytest.approx(2 / 5, abs=1e-4)


def test_what_is_known_from_the_formulas_is_found(analysis):
    """Copies are found to be copies, whatever the prices are."""
    each = json.loads(RESULTS.read_text("utf-8"))["numbers"]["older"]["each"]
    for name, copied in {"ONCHAIN_AMOUNT_TOTAL": "daily_amount", "ONCHAIN_TX_WHALE": "1000+ BTC",
                         "ONCHAIN_TX_MID": "100-1000 BTC", "volume_log1p": "volume"}.items():
        assert each[name]["nearest"] == copied
        assert each[name]["alike"]["lowest"] == pytest.approx(1)
    for days in (20, 50, 200):
        assert each[f"TS_{days}"]["alike"]["all"] == pytest.approx(each[f"RVR_{days}"]["alike"]["all"])


def test_the_figure_counts_every_pair_once(analysis):
    results = json.loads(RESULTS.read_text("utf-8"))
    chart, twenty = results["charts"]["pairs"], results["numbers"]["twenty"]
    assert sum(chart["counts"]) == twenty["pairs"]
    close = chart["edges"].index(chart["close"])
    assert sum(chart["counts"][close:]) == twenty["close"] + twenty["same"]


def test_what_the_text_says_in_words_is_in_the_results():
    """No citation holds these sentences to the figures, so this does."""
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    twenty, older = held["twenty"], held["older"]["each"]
    assert twenty["answer"] == "no, but some are close"
    assert (twenty["same"], twenty["close"], twenty["can_be_made"]) == (0, 2, 0)
    assert [(one["one"], one["other"]) for one in twenty["alike"]] == [
        ("r1", "run_length"), ("change_30", "falls_share_21")]
    assert twenty["alike"][0]["all"] > 0 > twenty["alike"][1]["all"]
    # More than two thirds of the pairs are in the lowest bar.
    lowest = [one for one in twenty["lowest_of_each_pair"].values() if one < 0.1]
    assert len(lowest) > 2 / 3 * twenty["pairs"]

    assert older["TS_20"]["nearest"] == "falls_share_21"
    assert older["TS_20"]["alike"]["all"] < 0
    assert older["TS_20"]["result"]["name"] == "repeats one"
    assert older["run_magnitude_up"]["result"]["name"] == "repeats several together"
    assert older["garman_klass_vol"]["result"]["name"] == "close to one"
    assert older["garman_klass_vol"]["nearest"] == older["parkinson_vol"]["nearest"] == "vol_21"
    assert older["parkinson_vol"]["result"]["name"] == "repeats one"
    for name in ("ER_50", "ER_200"):
        assert older[name]["result"]["name"] == "something else"
    assert older["ER_50"]["nearest"] == "ER_21"
    copies = [name for name, one in older.items() if one["alike"]["lowest"] > 0.9999]
    assert sorted(copies) == ["ONCHAIN_AMOUNT_LOG", "ONCHAIN_AMOUNT_TOTAL", "ONCHAIN_TX_MID",
                              "ONCHAIN_TX_WHALE", "volume_log1p"]


def test_the_list_of_repeats_is_the_one_in_the_results():
    older = json.loads(RESULTS.read_text("utf-8"))["numbers"]["older"]["each"]
    text = (HERE / "article.md").read_text("utf-8")
    listed = text.split("This is what repeats what.")[1].split("**We expected more.**")[0]
    groups = {what: re.findall(r"`(\w+)`( \(\+\))?", names)
              for what, names in re.findall(r"^- \*\*(.+?):\*\*((?:.|\n(?!- ))+)", listed, re.M)}
    said = {name: "repeats several together" if star else "repeats one"
            for names in groups.values() for name, star in names}
    assert said == {name: one["result"]["name"] for name, one in older.items()
                    if one["result"]["line"] <= 2}
    beside = {
        "Change of the day": {"r1"}, "Days in a row": {"run_length"},
        "Change over 30 days": {"change_30"}, "Change over 200 days": {"change_200"},
        "Falls against rises": {"falls_share_21"}, "How wild the days are": {"vol_21"},
        "Straight, or back and forth": {"ER_21"}, "How often it turns": {"switch_rate_49"},
        "Traded against usual": {"relative_volume_21"}, "Traded in a day": {"volume"},
        "Bitcoin moved in a day": {"daily_amount"},
        "Large transactions": {"1000+ BTC", "100-1000 BTC"},
    }
    assert {what: {older[name]["nearest"] for name, _ in names}
            for what, names in groups.items()} == beside


def test_what_was_added_after_the_review_is_said_as_it_is():
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    after = held["after_the_review"]
    assert after["falls_and_change_over_21_days"]["all"] < 0
    assert after["falls_and_change_over_21_days"]["lowest"] >= held["limits"]["same"]
    assert "RVR_50 and TS_50" in after["older_the_same_as_each_other"]
    # One figure is given for the two.
    week = held["day_of_the_week"]
    assert round(week["ONCHAIN_WHALE_TX_PCT"], 2) == round(week["ONCHAIN_DOM_PCT"], 2)
