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


@pytest.mark.parametrize("gain, low, high, first, second, answer", [
    (0.02, 0.005, 0.035, 0.01, 0.03, "yes"),
    (0.02, 0.005, 0.035, -0.001, 0.04, "a little"),
    (0.008, 0.001, 0.015, 0.01, 0.01, "a little"),
    # Surely there and surely too small: the first line that fits.
    (0.004, 0.001, 0.007, 0.01, 0.01, "a little"),
    (0.004, -0.001, 0.009, 0.01, 0.01, "no"),
    (-0.02, -0.03, -0.01, -0.01, -0.01, "no"),
    (0.02, -0.001, 0.04, 0.01, 0.01, "not clear"),
    (0.0, -0.01, 0.01, 0.01, 0.01, "not clear"),
])
def test_the_answer_is_the_first_line_that_fits(analysis, gain, low, high, first, second, answer):
    assert analysis.answer({"gain": gain, "low": low, "high": high,
                            "first_half": first, "second_half": second}) == answer


def test_what_is_known_of_a_day_ends_the_day_before(analysis):
    numpy = analysis.numpy
    values = numpy.random.default_rng(1).normal(size=(2, 100))
    weekday = numpy.arange(100) % 7
    known = analysis.price_knows(*values, weekday), analysis.day_before(values[0])
    changed = values.copy()
    changed[:, 60:] += 5
    after = analysis.price_knows(*changed, weekday), analysis.day_before(changed[0])
    for one, other in zip(known, after):
        numpy.testing.assert_array_equal(one[:61], other[:61])
        assert not numpy.array_equal(one[61], other[61])


def test_the_chain_is_taken_against_its_month(analysis):
    values = analysis.numpy.asarray([1.0] * 28 + [5.0, 1.0])
    found = analysis.day_before(values)
    assert analysis.numpy.isnan(found[:29]).all()
    assert found[29] == pytest.approx(4)


@pytest.mark.parametrize("ahead", [1, 7])
def test_nothing_is_learned_from_a_day_that_is_not_over(analysis, ahead):
    """Changing what could not be known yet leaves the first period's fit alone."""
    numpy = analysis.numpy
    random = numpy.random.default_rng(1)
    known = numpy.column_stack([numpy.ones(156), random.normal(size=156)])
    happened = random.normal(size=156)
    first = analysis.errors(known, happened, 0, 100, ahead)
    assert len(first) == 2
    late, last = happened.copy(), happened.copy()
    late[100 - ahead + 1:100] += 50
    last[100 - ahead] += 50
    assert analysis.errors(known, late, 0, 100, ahead)[0] == first[0]
    assert analysis.errors(known, last, 0, 100, ahead)[0] != first[0]


def test_the_gain_is_the_part_of_the_error_that_goes_away(analysis):
    numpy = analysis.numpy
    less = numpy.asarray([1.0, 3.0, 2.0, 2.0])
    found = analysis.gain(less, less - [0.1, 0.3, 0.0, 0.4])
    assert found["gain"] == pytest.approx(0.1)
    assert (found["first_half"], found["second_half"]) == pytest.approx((0.1, 0.1))
    assert found["low"] < 0.1 < found["high"]


def test_the_measures_are_of_the_day_they_stand_on(analysis):
    data = analysis.published()
    values = analysis.measures(data)
    assert set(values) == {*analysis.PRICE, *analysis.CHAIN, "traded"}
    assert {len(one) for one in values.values()} == {len(data["price"])}
    price, log = data["price"][-2:], analysis.numpy.log
    assert data["amounts"][-1]["date"] == price[-1]["date"] == analysis.LAST_DAY
    assert values["how_far"][-1] == pytest.approx(log(log(price[1]["high"] / price[1]["low"])))
    assert values["which_way"][-1] == pytest.approx(log(price[1]["close"] / price[0]["close"]))
    assert values["bitcoin_moved"][-1] == pytest.approx(log(data["amounts"][-1]["amount"]))
    assert values["fee_rate"][-1] == pytest.approx(log(data["fees"][-1]["median_rate"]))


def test_the_rules_find_nothing_where_nothing_is(analysis):
    assert analysis.made_up("nothing", 0, 1) == ("no", "no")


def test_the_rules_find_what_is_there(analysis):
    assert analysis.made_up("explains", 0.1, 1) == ("yes", "yes")
