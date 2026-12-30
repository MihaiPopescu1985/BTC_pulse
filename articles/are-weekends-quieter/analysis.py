"""Are weekends quieter than the rest of the week? What is computed.

One ratio for each of four measures, a weekend day against a weekday of the
same week, decides the answer by the table in `QUESTION.md`, which was
committed before this file existed. The order of the seven days is computed
beside it. The article's text quotes nothing that is not in the `results.json`
this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
"""

from __future__ import annotations

import itertools
import json
import platform
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import statsmodels
import statsmodels.api
from statsmodels.stats.multitest import multipletests

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "5a5a5e239bd489af5b21e1d6f7f99597a92e7ee1"
FIRST_DAY = "2017-08-21"
LAST_DAY = "2026-12-27"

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


def period(rows: list[dict]) -> list[dict]:
    """The rows from FIRST_DAY to LAST_DAY, with no day missing."""
    kept = [row for row in until(rows, LAST_DAY) if row[DAY_FIELD] >= FIRST_DAY]
    if kept[0][DAY_FIELD] != FIRST_DAY:
        raise DataProblem(f"{FIRST_DAY} is not in the data")
    consecutive(kept)
    return kept


def daily_rows() -> list[dict]:
    """One row per day, with the four measures."""
    header, *bands = fetch("daily_tx_size.json", DATASET_COMMIT)
    if header[0] != DAY_FIELD:
        raise DataProblem(f"the first column of the bands is {header[0]!r}")
    transactions = period(
        [{DAY_FIELD: day, "transactions": sum(counts)} for day, *counts in bands])
    amounts = period(
        [{DAY_FIELD: day, "amount": amount}
         for day, amount in fetch("daily_amounts.json", DATASET_COMMIT).items()])
    fees = period(
        [{DAY_FIELD: row[DAY_FIELD], "fee_rate": row["median_rate"]}
         for row in fetch("daily_fees.json", DATASET_COMMIT)])
    prices = period(
        [{DAY_FIELD: row["timestamp"], "high": row["high"], "low": row["low"]}
         for row in fetch("daily_price.json", DATASET_COMMIT)])
    for field in ("high", "low"):
        positive(prices, field)
    distances = [{"distance": float(numpy.log(row["high"] / row["low"]))} for row in prices]

    rows = [{**one, **two, **three, **four} for one, two, three, four
            in zip(transactions, amounts, fees, distances, strict=True)]
    for field in MEASURES:
        positive(rows, field)
    return rows


# --- analysis ----------------------------------------------------------------

MEASURES = ("transactions", "amount", "fee_rate", "distance")
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
WEEKDAYS = 5
# Weeks one week may still say something about a later one.
HAC_LAGS = 8
# 5% shared by the four measures.
LEVEL = 0.05
RANGE_LEVEL = LEVEL / len(MEASURES)
# How far from the same a ratio has to be before the difference matters.
LESS, MORE = 0.9, 1.11
SHUFFLES = 1_000
SEED = 1


def by_week(rows: list[dict], field: str) -> numpy.ndarray:
    """The logarithms of a field, one line of seven days per week, Monday first."""
    if date.fromisoformat(rows[0][DAY_FIELD]).weekday() != 0 or len(rows) % len(DAYS):
        raise DataProblem("the days are not whole weeks from Monday")
    values = numpy.asarray([row[field] for row in rows], dtype=float)
    return numpy.log(values).reshape(-1, len(DAYS))


def weekend_against_weekdays(weeks: numpy.ndarray) -> numpy.ndarray:
    """One figure per week: its weekend days less its weekdays, in logarithms."""
    return weeks[:, WEEKDAYS:].mean(axis=1) - weeks[:, :WEEKDAYS].mean(axis=1)


def average(values: numpy.ndarray):
    """The average over the weeks, fitted so that its range allows for
    neighbouring weeks resembling each other."""
    return statsmodels.api.OLS(values, numpy.ones(len(values))).fit(
        cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS})


def ratio(weeks: numpy.ndarray) -> dict:
    """What a weekend day has for each 1 that a weekday has, and its range."""
    fitted = average(weekend_against_weekdays(weeks))
    low, high = fitted.conf_int(alpha=RANGE_LEVEL)[0]
    return {"ratio": float(numpy.exp(fitted.params[0])),
            "low": float(numpy.exp(low)), "high": float(numpy.exp(high))}


def result(r: float, low: float, high: float, halves: tuple[float, float]) -> dict:
    """The first line of the table in QUESTION.md that fits."""
    apart = high < 1 or low > 1
    one_side = max(halves) < 1 or min(halves) > 1
    if apart and not one_side:
        return {"line": 1, "name": "depends on the period"}
    if high < 1:
        return {"line": 2, "name": "quieter"} if r <= LESS else {
            "line": 3, "name": "quieter, but too little to matter"}
    if low > 1:
        return {"line": 4, "name": "busier"} if r >= MORE else {
            "line": 5, "name": "busier, but too little to matter"}
    if LESS <= low and high <= MORE:
        return {"line": 6, "name": "about the same"}
    return {"line": 7, "name": "undecided"}


def answer(names: list[str]) -> str:
    """Yes when all are quieter, no when none is, partly otherwise."""
    quieter = names.count("quieter")
    return "yes" if quieter == len(names) else "partly" if quieter else "no"


def days_in_order(weeks: numpy.ndarray) -> dict:
    """The seven days against the average of their own week, busiest first.

    An order comes out of anything, so every pair of days is tested, and the
    p-values are corrected together.
    """
    own = weeks - weeks.mean(axis=1, keepdims=True)
    levels = own.mean(axis=0)
    order = [int(day) for day in numpy.argsort(-levels, kind="stable")]

    pairs = list(itertools.combinations(range(len(DAYS)), 2))
    p_values = [average(weeks[:, one] - weeks[:, other]).pvalues[0] for one, other in pairs]
    apart, corrected, *_ = multipletests(p_values, alpha=LEVEL, method="holm")
    told = dict(zip(pairs, apart))

    return {
        "levels": {DAYS[day]: float(numpy.exp(levels[day])) for day in range(len(DAYS))},
        "order": [DAYS[day] for day in order],
        "neighbours_alike": [
            [DAYS[one], DAYS[other]] for one, other in zip(order, order[1:])
            if not told[min(one, other), max(one, other)]
        ],
        "pairs": len(pairs),
        "pairs_apart": int(apart.sum()),
        "p": {f"{DAYS[one]}_{DAYS[other]}": float(p)
              for (one, other), p in zip(pairs, corrected)},
    }


def order_of(weeks: numpy.ndarray) -> dict:
    """The order of the days alone, with the neighbours too close to tell apart."""
    days = days_in_order(weeks)
    return {name: days[name] for name in ("order", "neighbours_alike")}


def shuffled(weeks: numpy.ndarray) -> dict:
    """How often a weekend is found when the days of each week are shuffled."""
    random = numpy.random.default_rng(SEED)
    found = 0
    for _ in range(SHUFFLES):
        one = ratio(random.permuted(weeks, axis=1))
        found += one["high"] < 1 or one["low"] > 1
    return {"times": SHUFFLES, "found": int(found), "share": found / SHUFFLES}


def by_year(weeks: numpy.ndarray, mondays: list[str]) -> dict:
    """The ratio of each year, a week belonging to the year of its Monday."""
    years = numpy.asarray([monday[:4] for monday in mondays])
    return {str(year): ratio(weeks[years == year]) for year in numpy.unique(years)}


def one_measure(weeks: numpy.ndarray, mondays: list[str]) -> dict:
    """Everything said about one measure."""
    whole = ratio(weeks)
    middle = len(weeks) // 2
    first, second = ratio(weeks[:middle]), ratio(weeks[middle:])
    lower = int((weekend_against_weekdays(weeks) < 0).sum())
    return {
        **whole,
        "less": {"size": 1 - whole["ratio"],
                 "from": 1 - whole["high"], "to": 1 - whole["low"]},
        "halves": {"first": {**first, **order_of(weeks[:middle])},
                   "second": {**second, **order_of(weeks[middle:])}},
        "result": result(whole["ratio"], whole["low"], whole["high"],
                         (first["ratio"], second["ratio"])),
        "how_often": {"weeks": lower, "share": lower / len(weeks)},
        "years": by_year(weeks, mondays),
        "days": days_in_order(weeks),
        "shuffled": shuffled(weeks),
    }


def measure(rows: list[dict]) -> dict:
    """Every figure the article may quote."""
    mondays = [row[DAY_FIELD] for row in rows[::len(DAYS)]]
    measures = {name: one_measure(by_week(rows, name), mondays) for name in MEASURES}
    return {
        "weeks": len(mondays),
        "second_half_from": mondays[len(mondays) // 2],
        "range_level": 1 - RANGE_LEVEL,
        "limits": {"less": LESS, "more": MORE},
        "measures": measures,
        "answer": answer([one["result"]["name"] for one in measures.values()]),
    }


def weekdays(numbers: dict, rows: list[dict]) -> dict:
    """The seven days of each measure, as the article's figure draws them."""
    names = {"amount": "Bitcoin moved", "fee_rate": "Fee rate",
             "distance": "Price distance", "transactions": "Transactions"}
    first, last = rows[0][DAY_FIELD], rows[-1][DAY_FIELD]
    return {
        "of": f"{numbers['weeks']} weeks, {first} to {last} (UTC)",
        "groups": [
            [name, [100 * (numbers["measures"][key]["days"]["levels"][day] - 1) for day in DAYS]]
            for key, name in names.items()
        ],
    }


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
    rows = daily_rows()
    numbers = measure(rows)
    results = write(
        out or HERE / "results.json",
        rows=rows,
        numbers=numbers,
        charts={"weekdays": weekdays(numbers, rows)},
        libraries={
            "numpy": numpy.__version__,
            "statsmodels": statsmodels.__version__,
        },
        price_derived=True,
    )

    meta = results["meta"]
    print(f"{meta['n']} days, {meta['first_day']} to {meta['last_day']}")
    return 0


if __name__ == "__main__":
    # A stopped analysis is a message, not a traceback. The test keeps the
    # exception, where the traceback is the useful half.
    try:
        status = main()
    except DataProblem as problem:
        raise SystemExit(f"analysis.py: {problem}") from None
    raise SystemExit(status)
