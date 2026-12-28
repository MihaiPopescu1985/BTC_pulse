"""Has Bitcoin become calmer? What is computed.

One line through nine yearly medians decides the answer, by the table in
`QUESTION.md`, which was committed before this file existed. Everything else
here is reported beside it. The article's text quotes nothing that is not in
the `results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
"""

from __future__ import annotations

import json
import math
import platform
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import scipy
import statsmodels
import statsmodels.api
from scipy import signal

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the dataset is read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6"
FIRST_DAY = "2018-01-08"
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
DAY_FIELD = "timestamp"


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


def positive(rows: list[dict], field: str = "close", day: str = DAY_FIELD) -> None:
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


def daily_rows() -> list[dict]:
    """The candles from the day before FIRST_DAY, whose close the first change needs."""
    before = (date.fromisoformat(FIRST_DAY) - timedelta(days=1)).isoformat()
    kept = until(fetch("daily_price.json", DATASET_COMMIT), LAST_DAY)
    rows = [row for row in kept if row[DAY_FIELD] >= before]
    if rows[0][DAY_FIELD] != before:
        raise DataProblem(f"{before} is not in the data")
    consecutive(rows)
    for field in ("close", "high", "low"):
        positive(rows, field)
    return rows


# --- analysis ----------------------------------------------------------------

# A year here is 52 whole weeks, so that all have the same days of the week.
YEAR = 364
# From the first of the nine years to the last.
STEPS = 8
# How much smaller, or larger, an ordinary day has to be before it matters.
CALMER, WILDER = 0.8, 1.25
# The size of change, about 5%, that makes a day a wild one.
WILD = 0.05
# The share of days the shape compares with the median.
MOST = 0.95


def sizes(rows: list[dict]) -> dict[str, numpy.ndarray]:
    """How far each day moved, one line per year: from close to close, and within the day."""
    close, high, low = (
        numpy.asarray([row[field] for row in rows], dtype=float)
        for field in ("close", "high", "low")
    )
    return {
        "change": numpy.abs(numpy.diff(numpy.log(close))).reshape(-1, YEAR),
        "range": numpy.log(high / low)[1:].reshape(-1, YEAR),
    }


def times(medians: numpy.ndarray, years: numpy.ndarray) -> dict:
    """How many times larger an ordinary day became, from the first year to the last.

    A straight line through the logarithms of the medians, and its 95% interval.
    """
    fitted = statsmodels.api.OLS(
        numpy.log(medians), statsmodels.api.add_constant(years.astype(float)),
    ).fit()
    low, high = fitted.conf_int()[1]
    return {
        "times": float(numpy.exp(STEPS * fitted.params[1])),
        "low": float(numpy.exp(STEPS * low)),
        "high": float(numpy.exp(STEPS * high)),
        "p": float(fitted.pvalues[1]),
    }


def answer(change: float, low: float, high: float) -> dict:
    """The first line of the table in QUESTION.md that fits."""
    if high < 1 and change <= CALMER:
        return {"line": 1, "answer": "yes, calmer"}
    if low > 1 and change >= WILDER:
        return {"line": 2, "answer": "no, wilder"}
    if high < 1 or low > 1:
        return {"line": 3, "answer": "it changed, but too little to matter"}
    if low >= CALMER and high <= WILDER:
        return {"line": 4, "answer": "no, about the same"}
    return {"line": 5, "answer": "undecided: the range is too wide"}


def by_year(rows: list[dict], size: dict[str, numpy.ndarray]) -> dict:
    """What each year looked like, under the calendar year most of it falls in."""
    days = [date.fromisoformat(row[DAY_FIELD]) for row in rows[1:]]
    years = {}
    for k, (change, travelled) in enumerate(zip(size["change"], size["range"], strict=True)):
        first, last = days[k * YEAR], days[(k + 1) * YEAR - 1]
        median = float(numpy.median(change))
        years[str(days[k * YEAR + YEAR // 2].year)] = {
            "first_day": first.isoformat(),
            "last_day": last.isoformat(),
            "median": median,
            "range": float(numpy.median(travelled)),
            "wild_days": int((change >= WILD).sum()),
            "shape": float(numpy.quantile(change, MOST)) / median,
        }
    return years


def without_one(medians: numpy.ndarray, years: numpy.ndarray, names: list[str]) -> dict:
    """The main figure with each year left out in turn, and the answer it would give."""
    found = {}
    for left_out, name in zip(years, names, strict=True):
        kept = years != left_out
        figure = times(medians[kept], years[kept])
        found[name] = {**figure, **in_words(figure),
                       **answer(figure["times"], figure["low"], figure["high"])}
    less = [figure["less"] for figure in found.values()]
    lines = [figure["line"] for figure in found.values()]
    return {"most_less": max(less), "least_less": min(less), "years": found,
            "calmer": lines.count(1), "undecided": lines.count(5)}


def tried(fades: int, tries: int = 2000) -> dict:
    """How often the method reports a change in made-up prices, by what was put there.

    Their wildness comes and goes, and a stretch of it half fades in `fades` days.
    Once nothing else happens, and once the days end up half as large.
    """
    random = numpy.random.default_rng(1)
    years, days = 9, 9 * YEAR
    keep, settle, spread = 0.5 ** (1 / fades), 3000, 0.45
    halving = 0.5 ** numpy.linspace(0, 1, days)
    reported = {"nothing": 0, "halving": 0}
    for _ in range(tries):
        noise = random.standard_normal(days + settle)
        stretches = signal.lfilter([math.sqrt(1 - keep ** 2)], [1, -keep], noise)[settle:]
        size = numpy.exp(spread * stretches) * numpy.abs(random.standard_t(4, days))
        for name, moves in (("nothing", size), ("halving", size * halving)):
            medians = numpy.median(moves.reshape(years, YEAR), axis=1)
            found = times(medians, numpy.arange(years))
            reported[name] += found["high"] < 1 or found["low"] > 1
    return {"tries": tries, "fades": fades, **{name: count / tries for name, count in reported.items()}}


def yearly(numbers: dict) -> dict:
    """The yearly medians and the line through them, as the article's figure draws them."""
    years = numbers["years"]
    medians = numpy.asarray([year["median"] for year in years.values()])
    each = numpy.arange(len(medians))
    fitted = statsmodels.api.OLS(
        numpy.log(medians), statsmodels.api.add_constant(each.astype(float)),
    ).fit()
    first, last = min(y["first_day"] for y in years.values()), max(
        y["last_day"] for y in years.values())
    return {
        "of": f"an ordinary day's price change in each year, {first} to {last} (UTC)",
        "groups": [[name, year["median"]] for name, year in years.items()],
        "line": [float(value) for value in numpy.exp(fitted.fittedvalues)],
    }


def in_words(figure: dict) -> dict:
    """The same figure as the share by which days became smaller; below zero is larger."""
    return {"less": 1 - figure["times"], "at_most": 1 - figure["low"],
            "at_least": 1 - figure["high"], "or_more": figure["high"] - 1}


def measure(rows: list[dict]) -> dict:
    """Every figure the article may quote."""
    size = sizes(rows)
    medians = {name: numpy.median(values, axis=1) for name, values in size.items()}
    years = numpy.arange(len(medians["change"]))
    each_year = by_year(rows, size)
    main_figure, by_range = (times(medians[name], years) for name in ("change", "range"))
    return {
        "days": size["change"].size,
        "thresholds": {"calmer": CALMER, "wilder": WILDER, "wild": WILD},
        "change": {**main_figure, **in_words(main_figure)},
        "verdict": answer(main_figure["times"], main_figure["low"], main_figure["high"]),
        "range": {**by_range, **in_words(by_range)},
        "range_verdict": answer(by_range["times"], by_range["low"], by_range["high"]),
        "without_one": without_one(medians["change"], years, list(each_year)),
        "range_without_one": without_one(medians["range"], years, list(each_year)),
        "tried": {"two_months": tried(60), "a_year": tried(365)},
        "years": each_year,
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
        # The first row only lends its close to the first change.
        rows=rows[1:],
        numbers=numbers,
        charts={"years": yearly(numbers)},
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
    # A stopped analysis is a message, not a traceback. The test keeps the
    # exception, where the traceback is the useful half.
    try:
        status = main()
    except DataProblem as problem:
        raise SystemExit(f"analysis.py: {problem}") from None
    raise SystemExit(status)
