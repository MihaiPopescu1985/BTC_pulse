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


def force(confirmed=True, felt_by=(), shared=False):
    return {"confirmed": confirmed, "felt_by": list(felt_by), "shared": shared}


def test_the_answer_is_the_first_line_that_fits(analysis):
    def line(*forces):
        return analysis.answer(list(forces))["line"]
    assert line() == 1
    assert line(force(False)) == 2
    assert line(force(felt_by=("moved", "merged")), force(felt_by=("range", "moved"), shared=True)) == 3
    assert line(force(False), force(felt_by=("moved", "merged"))) == 4
    assert line(force(felt_by=("moved",))) == 5


def test_a_force_is_confirmed_by_its_own_match_and_whatever_its_sign(analysis):
    one = analysis.numpy.array([[0.7, 0.7, 0.6, 0.1, 0.5, 0.1], [0, 0, 0, 0.7, 0.6, 0.7]])
    first, second = analysis.compared(one, -one[::-1])
    assert first["confirmed"] and first["shared"] and first["closed_number"] == 1
    assert first["felt_by"] == ["range", "traded", "moved", "fee_rate"]
    assert first["closed"] == pytest.approx(first["older"])
    assert second["confirmed"] and not second["shared"]
    # Two that match the same one: only the better match is confirmed.
    twice = analysis.compared(analysis.numpy.array([one[0], one[0] + [0, 0, 0, 0.1, 0, 0]]), one[:1])
    assert [found["confirmed"] for found in twice] == [True, False]
    assert not analysis.compared(one[:1], one[:0])[0]["confirmed"]


def test_what_is_usual_comes_only_from_the_same_weekday_before(analysis):
    days = analysis.pandas.date_range("2020-01-01", periods=140).strftime("%Y-%m-%d")
    values = analysis.pandas.DataFrame({"a": [float(day % 7) for day in range(140)]}, index=days)
    assert (analysis.unusual(values)["a"] == 0).all() and len(analysis.unusual(values)) == 140 - 91
    later = values.copy()
    later.iloc[120, 0] = 100
    changed = analysis.unusual(later)["a"]
    assert changed[changed != 0].index.tolist() == [days[120]]


def test_moving_apart_keeps_each_measure_and_breaks_the_link(analysis):
    random = analysis.numpy.random.default_rng(1)
    same = analysis.numpy.repeat(random.normal(size=(1500, 1)), 6, axis=1)
    apart = analysis.moved_apart(same, random)
    assert (analysis.numpy.sort(apart, axis=0) == analysis.numpy.sort(same, axis=0)).all()
    assert abs(analysis.numpy.corrcoef(apart.T)[0, 1:]).max() < 0.15


@pytest.mark.parametrize("loads, forces, line", [
    ([], 0, 1),
    ([[0.7] * 6], 1, 3),
    ([[0.8, 0.8, 0, 0, 0, 0], [0, 0, 0.7, 0.7, 0.7, 0.7]], 2, 4)])
def test_forces_that_were_put_in_are_found(analysis, monkeypatch, loads, forces, line):
    monkeypatch.setattr(analysis, "MOVES", 200)
    numpy, random = analysis.numpy, analysis.numpy.random.default_rng(3)
    loads = numpy.array(loads, dtype=float).reshape(-1, 6)
    days = analysis.pandas.date_range("2017-08-17", "2026-12-30").strftime("%Y-%m-%d")
    values = random.normal(size=(len(days), len(loads))) @ loads
    values = values + random.normal(size=(len(days), 6)) * numpy.sqrt(1 - (loads ** 2).sum(axis=0))
    found, _ = analysis.judged(
        analysis.pandas.DataFrame(values, index=days, columns=list(analysis.MEASURES)))
    assert (found["days"]["older"]["n"], found["days"]["closed"]["n"]) == (1872, 1460)
    assert found["confirmed"] == forces and found["answer"]["line"] == line


def test_what_the_text_says_in_words_is_in_the_results():
    """No citation holds these sentences to the figures, so this does."""
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    assert held["answer"]["name"] == "separate forces"
    assert (held["confirmed"], held["shared"], held["how_many_is_answered"]) == (1, 0, False)
    market, chain = held["forces"]
    assert market["confirmed"] and not chain["confirmed"]
    assert market["felt_by"] == ["range", "traded"]
    network = ("moved", "transactions", "fee_rate", "merged")
    limit = held["limits"]["feels"]
    # Weakly, and most in another place each time. Later alone, it would be shared.
    assert max(network, key=lambda name: abs(market["older"][name])) == "fee_rate"
    assert max(network, key=lambda name: abs(market["closed"][name])) == "moved"
    assert all(abs(market["older"][name]) < limit for name in network)
    assert market["closed"]["moved"] >= limit
    assert min(market[part]["moved"] for part in ("older", "closed")) >= 0.2

    assert max(network, key=lambda name: abs(chain["older"][name])) == "transactions"
    assert max(network, key=lambda name: abs(chain["closed"][name])) == "merged"
    assert chain["closed"]["merged"] < 0 < chain["closed"]["transactions"]
    before, after = (held["correlations"][part]["transactions"] for part in ("older", "closed"))
    assert before["moved"] > 0.2 and before["fee_rate"] > 0.2
    assert after["moved"] < 0 and after["merged"] < -0.5

    for part in ("older", "closed"):
        told = market["described"][part]
        assert told["memory"]["1"] > 0.5 and abs(told["memory"]["30"]) < 0.2
        assert abs(told["direction"]) < 0.01
    for other in held["other_weeks"].values():
        assert other["answer"] == held["answer"] and other["confirmed"] == 1
        assert other["forces"][0]["confirmed"]
        assert other["forces"][0]["felt_by"] == ["range", "traded"]


def test_what_was_added_after_the_review_is_said_as_it_is():
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    after = held["after_the_review"]
    assert all(memory["1"] > 0.5 for memory in after["network_force_memory"].values())
    assert after["market_force_alike_on_the_chain"] < held["limits"]["alike"] <= held["forces"][0]["alike"]
    network = held["forces"][1]["older"]
    limit = held["limits"]["feels"]
    assert [name for name, one in network.items() if abs(one) >= limit] == ["transactions"]
    assert limit - 0.01 < network["moved"] < limit
    # Two short periods, by the month.
    days = held["forces"][0]["described"]["closed"]["strongest_days"]
    first = [day for day in days if "2026-01-31" <= day <= "2026-02-07"]
    second = [day for day in days if "2026-11-21" <= day <= "2026-12-06"]
    assert len(days) == 10 and len(first) + len(second) == 9
