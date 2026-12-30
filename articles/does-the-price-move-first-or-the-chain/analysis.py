"""Does the price move first, or the chain? What is computed.

For two measures of the price and seven of the chain, what a day of the one says
about the next day of the other, beyond what the other's own past says. The
tables in `QUESTION.md`, which was committed before this file existed, turn that
into an answer. The article's text quotes nothing that is not in the
`results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
    python analysis.py tried    # the rules on made-up histories, printed
"""

from __future__ import annotations

import json
import platform
import re
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import scipy
import statsmodels
import statsmodels.api
from numpy.lib.stride_tricks import sliding_window_view
from scipy import stats

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "6a3ed7e065be6a20989f310e51f31bf4a880fc28"
FIRST_DAY = "2017-08-17"
# Two of the measures are changes, and need the day before.
FIRST_CHAIN_DAY = "2017-08-16"
LAST_DAY = "2026-12-29"

# --- loader v2 (copied from articles/_template) ------------------------------
#
# v2 refuses the dataset's own last day. That day may still be in progress, so
# its close is provisional and its totals are low -- the published datasets say
# so themselves, the viewer will not plot it and the catalogue will not nominate
# it. An analysis had no such guard: `until` checked that the day was there, not
# that it was over, and an article pinned its final observation to a day the
# data had not finished writing. The cost that time was a seventh digit; an
# analysis run half an hour after midnight would take a thirty-minute day for a
# whole one.
# A published dataset is read at the pinned commit, over the network, so the
# analysis does not depend on the working tree it happens to sit beside. The
# checks are the ones that would otherwise be found out in the numbers rather
# than here: a missing day shifts every lag by one, and a close of zero takes a
# logarithm down with it.

REPO = "MihaiPopescu1985/BTC_pulse"
RAW = "https://raw.githubusercontent.com/{repo}/{commit}/datasets/{name}"
CACHE = HERE / ".cache"
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The published name for the day of a row, in every dataset.
DAY_FIELD = "date"


class DataProblem(Exception):
    """The data is not what the analysis was written for. Stop, do not patch."""


def pinned() -> None:
    """Refuse to run from the template's placeholders."""
    if DATASET_COMMIT == "0" * 40 or not DAY.match(LAST_DAY):
        raise DataProblem("pin DATASET_COMMIT and LAST_DAY before running this")


def fetch(name: str, commit: str) -> list[dict]:
    """One published dataset at one commit, kept in `.cache/` between runs."""
    cached = CACHE / f"{commit}-{name}"
    if cached.exists():
        return json.loads(cached.read_text("utf-8"))
    with urllib.request.urlopen(
        RAW.format(repo=REPO, commit=commit, name=name), timeout=60,
    ) as response:
        payload = response.read().decode("utf-8")
    CACHE.mkdir(exist_ok=True)
    cached.write_text(payload, "utf-8")
    return json.loads(payload)


def consecutive(rows: list[dict], day: str = DAY_FIELD) -> None:
    """Every day present, exactly once, in order."""
    days = [date.fromisoformat(row[day]) for row in rows]
    for before, after in zip(days, days[1:]):
        if after - before != timedelta(days=1):
            raise DataProblem(f"the days jump from {before} to {after}")


def positive(rows: list[dict], field: str, day: str = DAY_FIELD) -> None:
    """No price of zero or less, which a ratio or a logarithm would not survive."""
    bad = [row[day] for row in rows if not row[field] > 0]
    if bad:
        raise DataProblem(f"{len(bad)} rows have a {field} of zero or less, from {bad[0]}")


def until(rows: list[dict], last_day: str, day: str = DAY_FIELD) -> list[dict]:
    """The rows up to and including `last_day`, which must be a finished day.

    Refuses the dataset's own final row: a day the data has not moved past is
    a day that may still be in progress, and a figure resting on it is
    provisional whatever the commit says.
    """
    kept = [row for row in rows if row[day] <= last_day]
    if not kept:
        raise DataProblem(f"no rows at or before {last_day}")
    if kept[-1][day] != last_day:
        raise DataProblem(f"{last_day} is not in the data; it ends at {kept[-1][day]}")
    if rows[-1][day] == last_day:
        raise DataProblem(
            f"{last_day} is the last day in this dataset, which may still be "
            "in progress; pick a day the data has moved past"
        )
    return kept


def period(rows: list[dict], first_day: str) -> list[dict]:
    """The rows from a first day to LAST_DAY, with no day missing."""
    kept = [row for row in until(rows, LAST_DAY) if row[DAY_FIELD] >= first_day]
    if kept[0][DAY_FIELD] != first_day:
        raise DataProblem(f"{first_day} is not in the data")
    consecutive(kept)
    return kept


def table(name: str, commit: str = DATASET_COMMIT) -> list[dict]:
    """A dataset published as a header and lines, as one row per day."""
    header, *lines = fetch(name, commit)
    if header[0] != DAY_FIELD:
        raise DataProblem(f"the first column of {name} is {header[0]!r}")
    return [dict(zip(header, line, strict=True)) for line in lines]


def published() -> dict[str, list[dict]]:
    """The six datasets, one row per day in each."""
    price = period([{DAY_FIELD: row["timestamp"], **row}
                    for row in fetch("daily_price.json", DATASET_COMMIT)], FIRST_DAY)
    for field in ("high", "low", "close"):
        positive(price, field)
    amounts = [{DAY_FIELD: day, "amount": amount}
               for day, amount in fetch("daily_amounts.json", DATASET_COMMIT).items()]
    chain = {"amounts": amounts, "bands": table("daily_tx_size.json"),
             "fees": fetch("daily_fees.json", DATASET_COMMIT),
             "coins": fetch("daily_coins.json", DATASET_COMMIT),
             "addresses": table("daily_addresses.json")}
    chain = {name: period(rows, FIRST_CHAIN_DAY) for name, rows in chain.items()}
    for name, field in (("amounts", "amount"), ("fees", "median_rate"),
                        ("coins", "created"), ("coins", "spent")):
        positive(chain[name], field)
    return {"price": price} | chain


# --- the measures of a day ---------------------------------------------------

PRICE = ("how_far", "which_way")
CHAIN = ("bitcoin_moved", "transactions", "very_large", "fee_rate", "splitting",
         "largest_holders", "addresses")


def measures(data: dict[str, list[dict]]) -> dict[str, numpy.ndarray]:
    """One value for each day, from FIRST_DAY, for the two and the seven."""
    def column(name: str, field: str) -> numpy.ndarray:
        return numpy.asarray([row[field] for row in data[name]], dtype=float)

    def columns(name: str, start: str = "") -> numpy.ndarray:
        fields = [f for f in data[name][0] if f != DAY_FIELD and f.startswith(start)]
        return numpy.column_stack([column(name, field) for field in fields])

    log = numpy.log
    counts = columns("bands")
    held = columns("addresses", "bitcoin in")
    share = held[:, -1] / held.sum(axis=1)
    holding = log(columns("addresses", "addresses with").sum(axis=1))
    change = numpy.diff(log(column("price", "close")))
    # The chain has one day more in front, which the two changes use up.
    return {
        "how_far": log(column("price", "high") / column("price", "low")),
        "which_way": numpy.concatenate([[numpy.nan], change]),
        "bitcoin_moved": log(column("amounts", "amount"))[1:],
        "transactions": log(counts.sum(axis=1))[1:],
        "very_large": log(counts[:, -1] / counts.sum(axis=1))[1:],
        "fee_rate": log(column("fees", "median_rate"))[1:],
        "splitting": log(column("coins", "created") / column("coins", "spent"))[1:],
        "largest_holders": numpy.diff(share),
        "addresses": numpy.diff(holding),
    }


# --- analysis ----------------------------------------------------------------

USUAL = 28
OWN_PAST = 7
# Days before the first one judged.
BEFORE = USUAL + OWN_PAST
HAC_LAGS = 28
TESTS = 2 * len(PRICE) * len(CHAIN)
# 5% shared by all the tests.
LEVEL = 0.05 / TESTS
# From here a relation is large enough to matter.
SIZE = 0.1
WEEK = 7


def against_usual(values: numpy.ndarray) -> numpy.ndarray:
    """Each day less the average of the 28 days before it."""
    out = numpy.full(len(values), numpy.nan)
    out[USUAL:] = values[USUAL:] - sliding_window_view(values, USUAL)[:-1].mean(axis=1)
    return out


def known_before(values: numpy.ndarray, judged: numpy.ndarray, weekday: numpy.ndarray,
                 *more: numpy.ndarray) -> numpy.ndarray:
    """What is known of a day without the other series: its weekday, and the
    ranks of the last seven days."""
    return numpy.column_stack(
        [weekday[judged] == day for day in range(1, 7)]
        + [stats.rankdata(values[judged - back]) for back in range(1, OWN_PAST + 1)]
        + [stats.rankdata(one[judged]) for one in more]).astype(float)


def left_of(values: numpy.ndarray, known: numpy.ndarray) -> numpy.ndarray:
    """What is left of the ranks when what is known is taken out, made standard."""
    known = statsmodels.api.add_constant(known)
    return stats.zscore(statsmodels.api.OLS(stats.rankdata(values), known).fit().resid)


def named(r: float, low: float, high: float, halves: tuple[float, float]) -> str:
    """The first table of QUESTION.md."""
    if (low > 0 or high < 0) and abs(r) >= SIZE and halves[0] * halves[1] > 0:
        return "says something"
    return "says little" if -SIZE < low and high < SIZE else "open"


def says(one: numpy.ndarray, other: numpy.ndarray, weekday: numpy.ndarray) -> dict:
    """What a day of the one says about the next day of the other."""
    judged = numpy.arange(BEFORE, len(other))
    known = known_before(other, judged, weekday)
    today, tomorrow = left_of(one[judged - 1], known), left_of(other[judged], known)
    fitted = statsmodels.api.OLS(tomorrow, today).fit(
        cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS})
    r = float(fitted.params[0])
    low, high = (float(end) for end in fitted.conf_int(LEVEL)[0])
    middle = len(judged) // 2
    halves = tuple(float(numpy.corrcoef(today[half], tomorrow[half])[0, 1])
                   for half in (slice(0, middle), slice(middle, None)))
    return {"r": r, "low": low, "high": high, "first_half": halves[0],
            "second_half": halves[1], "result": named(r, low, high, halves)}


def beside(one: numpy.ndarray, other: numpy.ndarray, weekday: numpy.ndarray) -> dict:
    """The same day in place of the next, and the average of the next seven."""
    judged = numpy.arange(BEFORE, len(other))
    known = known_before(other, judged, weekday)
    same = numpy.corrcoef(left_of(one[judged], known), left_of(other[judged], known))[0, 1]

    # The last days do not have seven after them.
    judged = judged[:len(judged) - WEEK + 1]
    known = known_before(other, judged, weekday)
    ahead = sliding_window_view(other, WEEK).mean(axis=1)[judged]
    week = numpy.corrcoef(left_of(one[judged - 1], known), left_of(ahead, known))[0, 1]
    return {"same_day": float(same), "next_seven_days": float(week)}


def knowing_the_month(one: numpy.ndarray, other: numpy.ndarray, raw: numpy.ndarray,
                      weekday: numpy.ndarray) -> float:
    """The main figure again, when the average of the other's own last 28 days,
    not taken against anything, is known too."""
    judged = numpy.arange(BEFORE, len(other))
    month = numpy.full(len(raw), numpy.nan)
    month[USUAL:] = sliding_window_view(raw, USUAL)[:-1].mean(axis=1)
    known = known_before(other, judged, weekday, month)
    return float(numpy.corrcoef(
        left_of(one[judged - 1], known), left_of(other[judged], known))[0, 1])


def pair(price_about_chain: str, chain_about_price: str) -> str:
    """The second table of QUESTION.md."""
    return {
        ("says something", "says little"): "price first",
        ("says little", "says something"): "chain first",
        ("says something", "says something"): "both ways",
        ("says little", "says little"): "neither",
    }.get((price_about_chain, chain_about_price), "open")


def answer(pairs: list[str]) -> str:
    """The first line of the third table of QUESTION.md that fits."""
    if "both ways" in pairs or ("price first" in pairs and "chain first" in pairs):
        return "it goes both ways"
    if "price first" in pairs:
        return "the price moves first"
    if "chain first" in pairs:
        return "the chain moves first"
    if set(pairs) == {"neither"}:
        return "neither says much about the other's next day"
    return "open"


def rounded(held):
    """The same figures to nine decimals. The last digits depend on how many
    threads the machine adds them up in, and the file must not."""
    if isinstance(held, dict):
        return {name: rounded(one) for name, one in held.items()}
    return round(held, 9) if isinstance(held, float) else held


def measure(rows: list[dict], values: dict[str, numpy.ndarray]) -> dict:
    """Every figure the article may quote."""
    days = [row[DAY_FIELD] for row in rows]
    weekday = numpy.asarray([date.fromisoformat(day).weekday() for day in days])
    # Which way the price goes is used as it is.
    ready = {name: one if name == "which_way" else against_usual(one)
             for name, one in values.items()}

    out = {}
    for price in PRICE:
        found = {}
        for chain in CHAIN:
            both = {}
            for name, one, other in (("price_about_chain", price, chain),
                                     ("chain_about_price", chain, price)):
                both[name] = (says(ready[one], ready[other], weekday)
                              | beside(ready[one], ready[other], weekday))
                if price == "how_far" and both[name]["result"] == "says something":
                    both[name]["knowing_the_month"] = knowing_the_month(
                        ready[one], ready[other], values[other], weekday)
            found[chain] = both | {"pair": pair(
                both["price_about_chain"]["result"], both["chain_about_price"]["result"])}
        names = [one["pair"] for one in found.values()]
        out[price] = {"answer": answer(names), "each": found,
                      "pairs": {name.replace(" ", "_"): names.count(name) for name in (
                          "price first", "chain first", "both ways", "neither", "open")}}

    judged = len(days) - BEFORE
    return {
        "judged": {"days": judged, "first": days[BEFORE], "last": days[-1],
                   "second_half_from": days[BEFORE + judged // 2]},
        "tests": TESTS, "size": SIZE, "level": LEVEL,
        "results": {name.replace(" ", "_"): sum(
            one[way]["result"] == name for found in out.values() for one in found["each"].values()
            for way in ("price_about_chain", "chain_about_price"))
            for name in ("says something", "says little", "open")},
        **rounded(out),
    }


NAMES = {"bitcoin_moved": "Bitcoin moved", "transactions": "Transactions",
         "very_large": "Very large ones", "fee_rate": "Fee rate", "splitting": "Splitting",
         "largest_holders": "Largest holders", "addresses": "Addresses"}


def next_days(numbers: dict) -> dict:
    """The next day both ways round and the same day, as the article's figures
    draw them. The same day was measured both ways round too, and hardly differs,
    so the figure has the average."""
    judged = numbers["judged"]
    held = {price: [
        [name, [round((one["price_about_chain"]["same_day"]
                       + one["chain_about_price"]["same_day"]) / 2, 9),
                one["price_about_chain"]["r"], one["chain_about_price"]["r"]]]
        for name, one in ((NAMES[chain], numbers[price]["each"][chain]) for chain in CHAIN)]
        for price in PRICE}
    return {
        "of": f"{judged['days']} days, {judged['first']} to {judged['last']} (UTC)",
        "kinds": ["the same day", "price today, chain tomorrow", "chain today, price tomorrow"],
        "size": SIZE,
        "groups": held,
    }


# --- the rules on made-up histories ------------------------------------------


def made_up(seed: int, days: int = 3412) -> dict[str, tuple[str, ...]]:
    """One made-up history of each kind, and what the rules say about it."""
    random = numpy.random.default_rng(seed)
    weekday = numpy.arange(days) % 7
    week = numpy.asarray([0, 0, 0, 0, 0, -1, -1.2])[weekday]

    def slow(keeps: float) -> numpy.ndarray:
        """A series that keeps so much of the day before, with some wild days."""
        noise = random.standard_t(5, days + 300)
        out = numpy.zeros_like(noise)
        for day in range(1, len(noise)):
            out[day] = keeps * out[day - 1] + noise[day]
        return out[300:] / out.std()

    def ways(price: numpy.ndarray, chain: numpy.ndarray) -> tuple[str, str]:
        price, chain = against_usual(price + week), against_usual(chain + week)
        return says(price, chain, weekday)["result"], says(chain, price, weekday)["result"]

    out = {"nothing to do with each other": ways(slow(0.9), slow(0.9))}
    hidden = slow(0.97)
    far = stats.zscore(hidden + 0.8 * random.standard_normal(days))
    for part in (0.1, 0.15):
        chain = numpy.sqrt(1 - part ** 2) * slow(0.8)
        chain[1:] += part * far[:-1]
        out[f"the chain follows a day later, {part}"] = ways(far, chain)
    out["the chain reacts on the same day, 0.3"] = ways(
        far, 0.3 * far + numpy.sqrt(1 - 0.3 ** 2) * slow(0.8))
    for part in (0.3, 0.6):
        out[f"something hidden moves both, {part}"] = ways(
            far, part * stats.zscore(hidden) + numpy.sqrt(1 - part ** 2) * slow(0.8))
    return out


def tried(histories: int = 100) -> None:
    """How often each way "says something" on made-up histories, printed."""
    found = [made_up(seed) for seed in range(histories)]
    for kind in found[0]:
        price, chain = (sum(one[kind][way] == "says something" for one in found) for way in (0, 1))
        print(f"{kind}: price about the chain {price}, chain about the price {chain}, "
              f"of {histories}")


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
) -> dict:
    """The results, written where they can be committed, and returned.

    `price_derived` says whether any figure here was computed from
    `daily_price.json`. Pass it honestly: it decides what the file claims
    about its own terms.
    """
    results = {
        "meta": {
            "dataset_commit": DATASET_COMMIT,
            "first_day": rows[0][DAY_FIELD],
            "last_day": rows[-1][DAY_FIELD],
            "license": PRICE_DERIVED_LICENSE if price_derived else ANALYSIS_LICENSE,
            "n": len(rows),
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
    pinned()
    data = published()
    numbers = measure(data["price"], measures(data))
    results = write(
        out or HERE / "results.json",
        rows=data["price"],
        numbers=numbers,
        charts={"nextday": next_days(numbers)},
        libraries={
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "statsmodels": statsmodels.__version__,
        },
        price_derived=True,
    )

    meta = results["meta"]
    print(f"{meta['n']} days, {meta['first_day']} to {meta['last_day']}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["tried"]:
        tried()
        raise SystemExit(0)
    # A stopped analysis is a message, not a traceback. The test keeps the
    # exception, where the traceback is the useful half.
    try:
        status = main()
    except DataProblem as problem:
        raise SystemExit(f"analysis.py: {problem}") from None
    raise SystemExit(status)
