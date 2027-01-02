"""Did the news come before the strange days? What is counted.

How many economic entries Wikipedia's pages of world events have for the two
days before each strange day of Bitcoin, and before the ordinary day that
belongs to it. The rules are in `QUESTION.md`, which was committed before this
file existed. The article's text quotes nothing that is not in the
`results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py                  # count
    python analysis.py find-revisions   # once: which revision of each page to read
"""

from __future__ import annotations

import json
import platform
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import scipy
from scipy import stats

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The list of days comes from an article that was published before this one. Its
# figures were computed from the datasets at DATASET_COMMIT, to LAST_DAY. The news is read
# at the revisions in `revisions.json`, each the last one before AS_OF.

LIST_COMMIT = "75fdf1bc6d5df11532b57e7b3f0f334f24c115c3"
LIST = "articles/when-did-bitcoin-behave-strangely/results.json"
DATASET_COMMIT = "711116fafa3245283f158f8d7e9fd956a96042e5"
LAST_DAY = "2026-12-30"
AS_OF = "2027-01-01T00:00:00Z"
REVISIONS = HERE / "revisions.json"

REPO = "MihaiPopescu1985/BTC_pulse"
RAW = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php?"
CACHE = HERE / ".cache"
PAUSE = 3               # seconds between two requests to Wikipedia
TRIES = 5
DAY_FIELD = "date"


class DataProblem(Exception):
    """The data is not what the analysis was written for. Stop, do not patch."""


def asked(url: str) -> dict:
    """One answer, as JSON."""
    request = urllib.request.Request(url, headers={"User-Agent": "news-calendar-reader/1.0"})
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as refused:
            if refused.code != 429 or attempt == TRIES - 1:
                raise
            # Too many requests: wait for as long as the server asks.
            wait = refused.headers.get("Retry-After") or ""
            time.sleep(max(PAUSE, int(wait) if wait.isdigit() else 30))
    raise AssertionError("unreachable")


def kept(name: str, make) -> dict:
    """What `make` gives, kept in `.cache/` between runs."""
    path = CACHE / name
    if not path.exists():
        made = make()
        CACHE.mkdir(exist_ok=True)
        path.write_text(json.dumps(made), "utf-8")
    return json.loads(path.read_text("utf-8"))


def the_list() -> dict:
    """The strange moments and the ordinary days, as they were published."""
    found = kept(f"{LIST_COMMIT}-list.json",
                 lambda: asked(RAW.format(repo=REPO, commit=LIST_COMMIT, path=LIST)))
    if (found["meta"]["dataset_commit"], found["meta"]["last_day"]) != (DATASET_COMMIT, LAST_DAY):
        raise DataProblem("the list was made from other data")
    return found["numbers"]


# --- the pages ---------------------------------------------------------------

BEFORE = (2, 1)         # the days before that count
WITH_THE_DAY = (0,)     # the day itself, which decides nothing


def title(day: date) -> str:
    months = ("January February March April May June July August September October November "
              "December").split()
    return f"Portal:Current events/{day.year} {months[day.month - 1]} {day.day}"


def earlier(day: str, by: int) -> str:
    return (date.fromisoformat(day) - timedelta(days=by)).isoformat()


def needed(numbers: dict) -> list[str]:
    """Every day whose page is read."""
    return sorted({earlier(day, by) for day in numbers["search_list"] for by in BEFORE + WITH_THE_DAY})


def found_pages(titles: list[str], **more) -> dict[str, dict]:
    """The newest revision of each page that the question allows, by title."""
    answer = asked(WIKIPEDIA + urllib.parse.urlencode({
        "action": "query", "format": "json", "formatversion": 2, "prop": "revisions",
        "titles": "|".join(titles), "rvprop": "ids|timestamp", **more}))
    return {page["title"]: page["revisions"][0]
            for page in answer["query"]["pages"] if page.get("revisions")}


def find_revisions() -> None:
    """Write down the last revision of each page before AS_OF. Done once, before counting.

    Fifty pages to a request, one request after another, and a request of its own only
    for a page that was edited since: Wikipedia refuses whoever asks faster.
    """
    days = needed(the_list())
    titles = {day: title(date.fromisoformat(day)) for day in days}
    newest: dict[str, dict] = {}
    for start in range(0, len(days), 50):
        newest |= found_pages([titles[day] for day in days[start:start + 50]])
        time.sleep(PAUSE)
    found = {}
    for day in days:
        revision = newest.get(titles[day])
        if revision and revision["timestamp"] >= AS_OF:
            revision = found_pages([titles[day]], rvlimit=1, rvdir="older", rvstart=AS_OF).get(titles[day])
            time.sleep(PAUSE)
        if not revision or revision["timestamp"] >= AS_OF:
            raise DataProblem(f"there is no page for {day} from before {AS_OF}")
        found[day] = revision["revid"]
    REVISIONS.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n", "utf-8")


def read_pages(revisions: dict[str, int]) -> dict[str, str]:
    """The text of every page, fifty to a request."""
    numbers, texts = sorted(revisions.values()), {}
    for start in range(0, len(numbers), 50):
        answer = asked(WIKIPEDIA + urllib.parse.urlencode({
            "action": "query", "format": "json", "formatversion": 2, "prop": "revisions",
            "revids": "|".join(map(str, numbers[start:start + 50])),
            "rvprop": "ids|content", "rvslots": "main"}))
        for page in answer["query"].get("pages", []):
            for revision in page["revisions"]:
                texts[revision["revid"]] = (page["title"], revision["slots"]["main"]["content"])
        time.sleep(PAUSE)
    pages = {}
    for day, number in revisions.items():
        name, text = texts.get(number, (None, None))
        if name != title(date.fromisoformat(day)):
            raise DataProblem(f"revision {number} is not the page of {day}")
        pages[day] = text
    return pages


# --- the method, as QUESTION.md sets it --------------------------------------

TOPIC = "business and economy"
NAMES = re.compile(r"bitcoin|cryptocurrenc|blockchain", re.IGNORECASE)
PRICE = re.compile(r"\bpric|\bvalue|record high|all-time high", re.IGNORECASE)
SOURCE = re.compile(r"\[https?://\S+")
HEADING = re.compile(r"^\s*(?:;|''')\s*(.+?)\s*(?:''')?\s*$")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
SMALL_P = 0.05
ONE_ENTRY = 1.0
TIMES = 9999
SEED = 20270102


def counted(text: str) -> dict:
    """The entries of a page: those that count, and all of them."""
    topic, counts, every, naming, left_out = None, 0, 0, 0, 0
    for line in COMMENT.sub("", text).split("\n"):
        if line.startswith("*"):
            if not SOURCE.search(line):
                continue        # the name of a longer story, with its entries below it
            every += 1
            words = SOURCE.sub("", line)
            named = bool(NAMES.search(words))
            if named and PRICE.search(words):
                left_out += 1
            elif topic == TOPIC or named:
                counts += 1
                naming += named
        elif found := HEADING.match(line):
            topic = found[1].strip().lower()
    return {"counts": counts, "every": every, "naming": naming, "left_out": left_out}


def entries(day: str, pages: dict[str, dict], which: str, days: tuple[int, ...]) -> int:
    """How many entries the pages of some days before a day have."""
    return sum(pages[earlier(day, by)][which] for by in days)


def average(values, axis=-1):
    return numpy.mean(values, axis=axis)


def compared(strange: list[int], ordinary: list[int]) -> dict:
    """The average difference between the two days of each pair, and whether it is luck."""
    random = numpy.random.default_rng(SEED)
    difference = numpy.array(strange, dtype=float) - numpy.array(ordinary, dtype=float)
    p = stats.permutation_test(
        (difference,), average, permutation_type="samples", alternative="greater",
        n_resamples=TIMES, vectorized=True, rng=random).pvalue
    between = stats.bootstrap(
        (difference,), average, n_resamples=TIMES, method="percentile", rng=random,
    ).confidence_interval
    return {"pairs": len(difference), "strange": float(numpy.mean(strange)),
            "ordinary": float(numpy.mean(ordinary)), "difference": float(difference.mean()),
            "p": float(p), "low": float(between.low), "high": float(between.high),
            "strange_with_none": strange.count(0), "ordinary_with_none": ordinary.count(0)}


def answer(found: dict) -> dict:
    """The first line of the table that fits."""
    if found["p"] < SMALL_P:
        return {"line": 1, "name": "yes"}
    if found["high"] < ONE_ENTRY:
        return {"line": 2, "name": "no sign"}
    return {"line": 3, "name": "undecided"}


def after_the_review(pairs: list[dict], pages: dict[str, dict]) -> dict:
    """What a reader of the draft asked for. It decides nothing."""
    def total(which: str, kind: str) -> int:
        return sum(entries(one[kind], pages, which, BEFORE) for one in pairs)

    kinds = ("strange", "ordinary")
    return {
        "entries": sum(total("counts", kind) for kind in kinds),
        "naming_bitcoin": {**{kind: total("naming", kind) for kind in kinds},
                           "both": sum(total("naming", kind) for kind in kinds)},
        "left_out_for_the_price": sum(total("left_out", kind) for kind in kinds),
        "five_or_more": {kind: sum(one["entries"][at] >= 5 for one in pairs)
                         for at, kind in enumerate(kinds)},
    }


def strange_days(numbers: dict, pages: dict[str, dict], revisions: dict[str, int]) -> dict:
    """Every strange day, its entries, and the two pages they were counted on."""
    return {side: [
        {"day": day, "entries": entries(day, pages, "counts", BEFORE),
         "revisions": [revisions[earlier(day, by)] for by in BEFORE]}
        for day in sorted(one["day"] for one in some)]
        for side, some in numbers["moments"].items()}


def by_entries(pairs: list[dict]) -> dict:
    """How many days of each kind had no entry, one, two, and so on."""
    both = list(zip(*(one["entries"] for one in pairs), strict=True))
    return {"kinds": ["strange days", "ordinary days"], "days_before": len(BEFORE), "pairs": len(pairs),
            "groups": [[str(many), [kind.count(many) for kind in both]]
                       for many in range(max(map(max, both)) + 1)]}


def measure(numbers: dict, texts: dict[str, str]) -> dict:
    """Every figure of the article."""
    pages = {day: counted(text) for day, text in texts.items()}
    pairs = [one for one in numbers["ordinary"] if one["day"]]

    def compare(some: list[dict], which: str = "counts", days: tuple[int, ...] = BEFORE) -> dict:
        return compared([entries(one["for"], pages, which, days) for one in some],
                        [entries(one["day"], pages, which, days) for one in some])

    found = compare(pairs)
    found_pairs = [
        {"strange": one["for"], "side": one["side"], "ordinary": one["day"],
         "entries": [entries(day, pages, "counts", BEFORE) for day in (one["for"], one["day"])]}
        for one in pairs]
    return {
        "found": {**found, "answer": answer(found)},
        "beside": {
            "market": compare([one for one in pairs if one["side"] == "market"]),
            "chain": compare([one for one in pairs if one["side"] == "chain"]),
            "the_day_itself": compare(pairs, days=WITH_THE_DAY),
            "every_topic": compare(pairs, which="every"),
        },
        "without_ordinary": [
            {"day": one["for"], "side": one["side"], "entries": entries(one["for"], pages, "counts", BEFORE)}
            for one in numbers["ordinary"] if not one["day"]],
        "pairs": found_pairs,
        "with_some": {kind: sum(one["entries"][at] > 0 for one in found_pairs)
                      for at, kind in enumerate(("strange", "ordinary"))},
        "pages": len(pages),
        "limits": {"days_before": len(BEFORE), "one_entry": ONE_ENTRY, "times": TIMES},
    }


# --- the results -------------------------------------------------------------

# --- writer v3 ---------------------------------------------------------------
# `results.json` is the article's evidence and the only thing its text may
# quote. It is committed, so it has to be byte-identical from one run to the
# next: sorted keys, a fixed indent, no timestamp of the run and nothing random.
# `meta` is what makes the numbers checkable years from now -- which data, which
# days, how many, and which versions computed them.
#
# v2 refuses to write an infinity or a NaN. Python spells them `Infinity` and
# `NaN`, which no JSON parser outside Python will read, so the article's own
# page would be the thing that discovered it.
#
# v3 writes `meta.license`, and makes the caller say whether any figure came
# from the price. Our own data is CC0, but the price series is Binance's and we
# grant nothing on it, so results computed from it cannot be dedicated to the
# public domain by us. The caller has to answer because only it knows which
# datasets it read, and a wrong default here would be a licence claim nobody
# checked. `price_derived` has no default for that reason.


ANALYSIS_LICENSE = "Analysis CC0."
PRICE_DERIVED_LICENSE = (
    "Analysis CC0; contains values derived from Binance price data, which "
    "BTC_pulse does not license."
)


def write(
    out: Path,
    *,
    rows: list[dict],
    numbers: dict,
    charts: dict,
    libraries: dict,
    price_derived: bool,
    n: int,
) -> dict:
    """The results, written where they can be committed, and returned.

    `price_derived` says whether any figure here was computed from
    `daily_price.json`. Pass it honestly: it decides what the file claims
    about its own terms.
    """
    results = {
        "meta": {
            "dataset_commit": DATASET_COMMIT,
            "list_commit": LIST_COMMIT,
            "news_as_of": AS_OF,
            "first_day": rows[0][DAY_FIELD],
            "last_day": rows[-1][DAY_FIELD],
            "license": PRICE_DERIVED_LICENSE if price_derived else ANALYSIS_LICENSE,
            "n": n,
            "python": platform.python_version(),
            "libraries": libraries,
        },
        "numbers": numbers,
        "charts": charts,
    }
    out.write_text(
        json.dumps(
            results, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False,
        ) + "\n",
        "utf-8",
    )
    return results


def main(out: Path | None = None) -> int:
    """Compute everything the article claims, and write it down."""
    numbers = the_list()
    revisions = json.loads(REVISIONS.read_text("utf-8"))
    if sorted(revisions) != needed(numbers):
        raise DataProblem("revisions.json is not about the days that are needed")
    texts = kept("pages.json", lambda: read_pages(revisions))
    measured = measure(numbers, texts)
    pages = {day: counted(text) for day, text in texts.items()}
    measured["strange_days"] = strange_days(numbers, pages, revisions)
    measured["after_the_review"] = after_the_review(measured["pairs"], pages)
    results = write(
        out or HERE / "results.json",
        rows=[{DAY_FIELD: numbers["days"][end]} for end in ("first", "last")],
        numbers=measured,
        charts={"news": by_entries(measured["pairs"])},
        n=numbers["days"]["n"],
        libraries={"numpy": numpy.__version__, "scipy": scipy.__version__},
        price_derived=True,
    )
    print(results["numbers"]["found"])
    return 0


if __name__ == "__main__":
    # A stopped analysis is a message, not a traceback. The test keeps the
    # exception, where the traceback is the useful half.
    try:
        status = find_revisions() or 0 if sys.argv[1:] == ["find-revisions"] else main()
    except DataProblem as problem:
        raise SystemExit(f"analysis.py: {problem}") from None
    raise SystemExit(status)
