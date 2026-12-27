"""Is splitting and merging coins related to the fees? What is computed.

One rank correlation between two weekly series of changes decides the answer,
by the table in `QUESTION.md`, which was committed before this file existed.
Everything else here is reported beside it. The article's text quotes nothing
that is not in the `results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
"""

from __future__ import annotations

import json
import platform
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import scipy
import statsmodels
import statsmodels.api
from scipy import stats

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "dafff30ca1da870dc2bc5322175e3bda7ccc3937"
FIRST_DAY = "2017-01-02"
LAST_DAY = "2026-12-20"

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
    """One row per day: the median fee rate, the coins and the transactions."""
    fees = period(fetch("daily_fees.json", DATASET_COMMIT))
    coins = period(fetch("daily_coins.json", DATASET_COMMIT))
    header, *bands = fetch("daily_tx_size.json", DATASET_COMMIT)
    if header[0] != DAY_FIELD:
        raise DataProblem(f"the first column of the bands is {header[0]!r}")
    sizes = period([{DAY_FIELD: day, "transactions": sum(counts)} for day, *counts in bands])

    rows = [{**fee, **coin, **size} for fee, coin, size in zip(fees, coins, sizes, strict=True)]
    for field in ("median_rate", "created", "spent", "transactions"):
        positive(rows, field)
    return rows


# --- analysis ----------------------------------------------------------------

DAYS = 7
# Weeks one change may still say something about a later one.
HAC_LAGS = 8
# How large a correlation has to be before it is called one that matters.
MATTERS = 0.2
# The weeks a fee is ranked among, to call it cheap or expensive.
YEAR = 52
CHEAP, EXPENSIVE = 20, 80
# The fewest weeks the fees are moved by, in either direction.
SHIFT = 26


def by_week(rows: list[dict], field: str) -> numpy.ndarray:
    """A field as one line of seven days per week, Monday first."""
    if date.fromisoformat(rows[0][DAY_FIELD]).weekday() != 0 or len(rows) % DAYS:
        raise DataProblem("the days are not whole weeks from Monday")
    return numpy.asarray([row[field] for row in rows], dtype=float).reshape(-1, DAYS)


def weekly(rows: list[dict]) -> dict[str, numpy.ndarray]:
    """The three weekly series, each a logarithm. Splitting is above zero."""
    created, spent = (by_week(rows, name).sum(axis=1) for name in ("created", "spent"))
    return {
        "fee": numpy.log(numpy.median(by_week(rows, "median_rate"), axis=1)),
        "splitting": numpy.log(created / spent),
        "transactions": numpy.log(by_week(rows, "transactions").sum(axis=1)),
    }


def correlation(one: numpy.ndarray, other: numpy.ndarray) -> float:
    """Spearman's rank correlation."""
    return float(stats.spearmanr(one, other).statistic)


def rank_slopes(outcome: numpy.ndarray, *drivers: numpy.ndarray) -> list[dict]:
    """How far the ranks of an outcome follow those of each driver.

    With one driver the slope is Spearman's correlation. The intervals allow
    for neighbouring weeks saying something about each other.
    """
    ranks = [stats.zscore(stats.rankdata(values)) for values in drivers]
    fitted = statsmodels.api.OLS(
        stats.zscore(stats.rankdata(outcome)),
        statsmodels.api.add_constant(numpy.column_stack(ranks)),
    ).fit(cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS})
    return [
        {"slope": float(fitted.params[k]), "low": float(low), "high": float(high),
         "p": float(fitted.pvalues[k])}
        for k, (low, high) in enumerate(fitted.conf_int())
        if k > 0
    ]


def answer(r: float, low: float, high: float, halves: tuple[float, float]) -> dict:
    """The first line of the table in QUESTION.md that fits."""
    if low <= 0 <= high:
        return {"line": 1, "answer": "no relation found"} if abs(r) < MATTERS else {
            "line": 2, "answer": "undecided: too uncertain"}
    if abs(r) < MATTERS:
        return {"line": 3, "answer": "related, but too weakly to matter"}
    if r > 0 and min(halves) > 0:
        return {"line": 5, "answer": "yes: cheaper weeks go with more merging"}
    if r < 0 and max(halves) < 0:
        return {"line": 6, "answer": "yes, the other way round"}
    return {"line": 4, "answer": "undecided: it depends on the period"}


def cheap_and_expensive(fee: numpy.ndarray, splitting: numpy.ndarray) -> dict:
    """How many weeks leaned towards merging, in cheap weeks and expensive ones."""
    ranks = numpy.asarray([
        stats.percentileofscore(fee[week - YEAR:week], fee[week], kind="mean")
        for week in range(YEAR, len(fee))
    ])
    merging = splitting[YEAR:] < 0

    def among(chosen: numpy.ndarray) -> dict:
        return {"weeks": int(chosen.sum()), "merging": int(merging[chosen].sum()),
                "share": float(merging[chosen].mean())}

    return {
        "all": among(numpy.ones(len(ranks), dtype=bool)),
        "cheap": among(ranks <= CHEAP),
        "expensive": among(ranks >= EXPENSIVE),
    }


def shares(counts: dict, rows: list[dict]) -> dict:
    """The same counts, as the article's figure draws them."""
    first, last = rows[YEAR * DAYS][DAY_FIELD], rows[-1][DAY_FIELD]
    names = {"cheap": "Cheap weeks", "all": "All weeks", "expensive": "Expensive weeks"}
    return {
        "of": f"weeks when more coins were spent than created, {first} to {last} (UTC)",
        "groups": [[name, counts[key]["merging"], counts[key]["weeks"]]
                   for key, name in names.items()],
    }


def unrelated(fee: numpy.ndarray, splitting: numpy.ndarray, r: float) -> dict:
    """The same correlation where no week meets its own fee."""
    shifted = numpy.asarray([
        correlation(numpy.roll(fee, weeks), splitting)
        for weeks in range(SHIFT, len(fee) - SHIFT + 1)
    ])
    return {
        "shifts": len(shifted),
        "largest": float(numpy.abs(shifted).max()),
        "as_large": int((numpy.abs(shifted) >= abs(r)).sum()),
    }


def measure(rows: list[dict]) -> dict:
    """Every figure the article may quote."""
    week = weekly(rows)
    change = {name: numpy.diff(values) for name, values in week.items()}
    fee, splitting = change["fee"], change["splitting"]

    r = correlation(fee, splitting)
    [alone] = rank_slopes(splitting, fee)
    beside_fee, beside_transactions = rank_slopes(splitting, fee, change["transactions"])

    # The change from one half into the other belongs to neither.
    middle = len(week["fee"]) // 2
    halves = (
        correlation(fee[:middle - 1], splitting[:middle - 1]),
        correlation(fee[middle:], splitting[middle:]),
    )
    return {
        "weeks": len(week["fee"]),
        "changes": len(fee),
        "matters": MATTERS,
        "correlation": {"r": r, "low": alone["low"], "high": alone["high"], "p": alone["p"]},
        "halves": {"first": halves[0], "second": halves[1]},
        "verdict": answer(r, alone["low"], alone["high"], halves),
        "counts": cheap_and_expensive(week["fee"], week["splitting"]),
        "busy": {"fee": beside_fee, "transactions": beside_transactions},
        "unrelated": unrelated(fee, splitting, r),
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
        charts={"shares": shares(numbers["counts"], rows)},
        libraries={
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "statsmodels": statsmodels.__version__,
        },
        price_derived=False,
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
