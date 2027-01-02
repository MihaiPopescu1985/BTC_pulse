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


PAGE = """{{Current events|year=2020|month=01|day=02|content=
<!-- All news items below this line
;Business and economy
*Hidden in a comment. [https://example.org (A)]
-->
'''Armed conflicts and attacks'''
*[[A war]]
**Something happens. [https://example.org/bitcoin (A)]
**A town sells its [[Bitcoin]]. [https://example.org (B)]

;Business and economy
*[[A long story]]
**A bank closes. [https://example.org (C)] [https://example.org (D)]
*The price of bread rises. [https://example.org (E)]
*The price of bitcoin falls. [https://example.org (F)]
'''Sports'''
*Somebody wins. [https://example.org (G)]
}}"""


def test_an_entry_counts_by_its_topic_or_by_its_name(analysis):
    # The town, the bank and the bread. Not the bitcoin price, not a name that is only in an
    # address, not the headings of longer stories, and nothing from a comment.
    assert analysis.counted(PAGE) == {"counts": 3, "every": 6, "naming": 1, "left_out": 1}


def test_only_the_two_days_before_count(analysis):
    pages = {f"2020-03-{day:02d}": {"counts": 10 ** (day - 1)} for day in range(1, 6)}
    assert analysis.entries("2020-03-04", pages, "counts", analysis.BEFORE) == 110
    assert analysis.entries("2020-03-04", pages, "counts", analysis.WITH_THE_DAY) == 1000
    assert analysis.earlier("2020-03-01", 1) == "2020-02-29"


@pytest.mark.parametrize("p, high, line", [(0.049, 5, 1), (0.05, 0.99, 2), (0.05, 1, 3), (0.9, -1, 2)])
def test_the_answer_is_the_first_line_that_fits(analysis, p, high, line):
    assert analysis.answer({"p": p, "high": high})["line"] == line


@pytest.mark.parametrize("more, name", [(0, "no sign"), (2, "yes")])
def test_a_difference_that_was_put_in_is_found(analysis, more, name):
    random = analysis.numpy.random.default_rng(4)
    strange, ordinary = (random.poisson(1.2, 45) for _ in range(2))
    found = analysis.compared((strange + more * (random.random(45) < 0.6)).tolist(), ordinary.tolist())
    assert analysis.answer(found)["name"] == name
    assert found["low"] < found["difference"] < found["high"]


def test_the_days_are_the_published_ones(analysis):
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    beside = json.loads((HERE.parent / "when-did-bitcoin-behave-strangely" / "results.json").read_text("utf-8"))
    listed = {one["for"]: one["day"] for one in beside["numbers"]["ordinary"]}
    assert {one["strange"]: one["ordinary"] for one in held["pairs"]} == {
        strange: day for strange, day in listed.items() if day}
    assert {one["day"] for one in held["without_ordinary"]} == {
        strange for strange, day in listed.items() if not day}


def test_what_the_text_says_in_words_is_in_the_results(analysis):
    """No citation holds these sentences to the figures, so this does."""
    held = json.loads(RESULTS.read_text("utf-8"))["numbers"]
    text = (HERE / "article.md").read_text("utf-8")
    found, beside = held["found"], held["beside"]
    assert found["answer"]["name"] == "no sign"
    assert (round(found["strange"], 1), round(found["ordinary"], 1)) == (1.8, 1.6)
    assert len(held["without_ordinary"]) == 5
    assert all(one["p"] > 0.05 for one in beside.values())
    assert {beside["market"]["pairs"], beside["chain"]["pairs"]} == {22, 23}
    market, chain = held["strange_days"]["market"], held["strange_days"]["chain"]
    most = max(market + chain, key=lambda one: one["entries"])
    assert most["day"] == "2023-08-17" and sum(one["entries"] == most["entries"] for one in market + chain) == 1

    # A difference of half as much news again is inside the range.
    assert 0.4 < found["high"] / found["ordinary"] < 0.5 and found["low"] < 0
    assert held["after_the_review"]["left_out_for_the_price"] == 0
    assert "2022-02-28" in {one["day"] for one in held["without_ordinary"]}

    # Every link goes to the revision that was counted.
    revisions = json.loads((HERE / "revisions.json").read_text("utf-8"))
    for side, some in held["strange_days"].items():
        for at, one in enumerate(some):
            first, second = (f"https://en.wikipedia.org/w/index.php?oldid={revisions[analysis.earlier(one['day'], by)]}"
                             for by in (2, 1))
            assert (f"| `#numbers.strange_days.{side}.{at}.day date` | "
                    f"`#numbers.strange_days.{side}.{at}.entries count` | "
                    f"[first]({first}), [second]({second}) |") in text


def test_the_examples_are_on_the_pages(analysis):
    """What the text tells of three days is on the page it links to."""
    revisions = json.loads((HERE / "revisions.json").read_text("utf-8"))
    pages = analysis.kept("pages.json", lambda: analysis.read_pages(revisions))
    for day, words in {"2020-03-11": ["Dow Jones", "bear market", "E3 2020"],
                       "2022-02-27": ["freeze all assets of the [[Russian Central Bank"],
                       "2023-08-15": ["nationwide blackout", "importation of buses",
                                      "lowers the medium-term lending facility rate"]}.items():
        for word in words:
            assert word in pages[day]
