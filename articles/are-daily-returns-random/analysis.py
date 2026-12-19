"""Are Bitcoin's daily returns random? The computation behind the article.

Three questions, kept apart: the shape of the distribution, whether the
direction of one day predicts the next, and whether the size of one day
predicts the size of the next. `QUESTION.md` states each, the method, and what
was decided in advance would count as an answer.

Writes `results.json` beside itself. The article quotes nothing that is not in
there, and `test_analysis.py` holds the two together.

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
import pandas
import scipy
import scipy.stats
import statsmodels
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.stattools import acf

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "1d757a8206342e15116049ee8c24834ed0a04729"
LAST_DAY = "2026-12-13"

# --- loader v1 (copied from articles/_template) ------------------------------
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
    """The rows up to and including the last complete day, and no further."""
    kept = [row for row in rows if row[day] <= last_day]
    if not kept:
        raise DataProblem(f"no rows at or before {last_day}")
    if kept[-1][day] != last_day:
        raise DataProblem(f"{last_day} is not in the data; it ends at {kept[-1][day]}")
    return kept


def daily_price(commit: str, last_day: str) -> list[dict]:
    """The price dataset, cut at `last_day` and checked.

    The fields are the published ones: `timestamp`, `open`, `high`, `low`,
    `close`, `volume`, with the day as `YYYY-MM-DD` in UTC.
    """
    rows = until(fetch("daily_price.json", commit), last_day)
    consecutive(rows)
    positive(rows)
    return rows


# --- analysis ----------------------------------------------------------------
# One function per claim the article makes. Each takes the returns, or something
# derived from them, and returns plain numbers: the article quotes these and
# nothing else. Statistics come from numpy, scipy, statsmodels and pandas, never
# from arithmetic written here -- the estimator is the one thing in an article
# that nobody checks by reading it.

WINDOW = 30          # days in a rolling volatility window
YEAR = 365           # every day trades, so a year is 365 days and not 252
LAGS = 30            # autocorrelation out to a month
JOINT_LAGS = (10, 30)  # where Ljung-Box asks about all the lags at once
SIGMAS = (3, 4, 5)   # how far out the tails are counted
LARGEST = 10         # how many of the biggest moves are listed


def log_returns(rows: list[dict]) -> tuple[list[str], numpy.ndarray]:
    """Log returns, with the day each one ends on.

    `ln(close_t / close_t-1)`: log returns add over time, which is what lets a
    30-day volatility be a sum, and they treat a halving and a doubling as the
    same distance from nought.
    """
    closes = numpy.asarray([row["close"] for row in rows], dtype=float)
    return [row[DAY_FIELD] for row in rows[1:]], numpy.diff(numpy.log(closes))


def shape(returns: numpy.ndarray) -> dict:
    """How far the distribution is from a normal one."""
    statistic, pvalue = scipy.stats.jarque_bera(returns)
    return {
        "n_returns": int(returns.size),
        "mean_daily_return": float(returns.mean()),
        "daily_sd": float(returns.std(ddof=1)),
        "annualised_sd": float(returns.std(ddof=1) * numpy.sqrt(YEAR)),
        # The plain sample moments, Fisher's kurtosis: a normal scores 0, not 3.
        "skewness": float(scipy.stats.skew(returns)),
        "excess_kurtosis": float(scipy.stats.kurtosis(returns, fisher=True)),
        "jarque_bera": float(statistic),
        # With thousands of days this underflows to nought, which is itself the
        # answer and is recorded as it comes rather than dressed up.
        "jarque_bera_p": float(pvalue),
    }


def tails(returns: numpy.ndarray) -> dict:
    """Days that moved more than k standard deviations, against a normal's share.

    Counted from the mean, in standard deviations, so the question is about the
    spread and not about the drift.
    """
    z = (returns - returns.mean()) / returns.std(ddof=1)
    counted = {}
    for k in SIGMAS:
        expected = 2.0 * scipy.stats.norm.sf(k) * returns.size
        counted[f"days_beyond_{k}sd"] = int((numpy.abs(z) > k).sum())
        counted[f"days_beyond_{k}sd_if_normal"] = float(expected)
    return counted


def extremes(days: list[str], returns: numpy.ndarray) -> tuple[dict, list]:
    """The largest moves, and how surprising the largest is under two laws.

    A Student-t is fitted by maximum likelihood rather than assumed: its degrees
    of freedom are an answer in themselves, because that is the number that says
    how fat the tail is.
    """
    mean = returns.mean()
    sd = returns.std(ddof=1)
    z = (returns - mean) / sd
    order = numpy.argsort(numpy.abs(z))[::-1][:LARGEST]

    df, loc, scale = scipy.stats.t.fit(returns)
    biggest = int(order[0])
    move = float(returns[biggest])

    # One-sided, in the direction the day actually moved: the chance of a day at
    # least this extreme, and the wait that implies. Two-sided would halve the
    # wait and answer a question nobody asked about a fall.
    if move < 0:
        p_normal = float(scipy.stats.norm.cdf(move, loc=mean, scale=sd))
        p_student = float(scipy.stats.t.cdf(move, df, loc=loc, scale=scale))
    else:
        p_normal = float(scipy.stats.norm.sf(move, loc=mean, scale=sd))
        p_student = float(scipy.stats.t.sf(move, df, loc=loc, scale=scale))

    listed = [
        {
            "day": days[int(i)],
            "log_return": round(float(returns[int(i)]), 6),
            "percent": round(float(numpy.expm1(returns[int(i)]) * 100), 2),
            "sd": round(float(z[int(i)]), 2),
        }
        for i in order
    ]
    numbers = {
        "largest_move_day": days[biggest],
        "largest_move_percent": float(numpy.expm1(move) * 100),
        "largest_move_sd": float(z[biggest]),
        "largest_move_p_if_normal": p_normal,
        "largest_move_p_if_student_t": p_student,
        # `None` rather than an infinity: the writer refuses those, and a wait
        # the arithmetic cannot represent is better left unstated than faked.
        "largest_move_wait_days_if_normal": None if p_normal == 0 else 1.0 / p_normal,
        "largest_move_wait_days_if_student_t": 1.0 / p_student,
        "student_t_df": float(df),
        "student_t_loc": float(loc),
        "student_t_scale": float(scale),
    }
    return numbers, listed


def memory(series: numpy.ndarray, name: str) -> tuple[dict, list]:
    """Whether one day says anything about the next, at lags 1 to 30.

    Two readings of the same thing. The autocorrelation asks about each lag on
    its own, with statsmodels' band from Bartlett's formula, which widens as the
    lag grows rather than staying flat. Ljung-Box asks whether the first ten and
    the first thirty, taken together, are more than noise -- thirty separate
    tests at 95% are expected to flag one or two lags by chance, and that is the
    error this one does not make.
    """
    found = acf(series, nlags=LAGS, alpha=0.05, fft=False, result_object=True)
    values = numpy.asarray(found.acf)
    # statsmodels centres its interval on the estimate; the half-width is the
    # band a reader compares the estimate with.
    half = numpy.asarray(found.confint)[:, 1] - values
    outside = [lag for lag in range(1, LAGS + 1) if abs(values[lag]) > half[lag]]

    box = acorr_ljungbox(series, lags=list(JOINT_LAGS), return_df=True)
    numbers = {
        f"{name}_acf_lag1": float(values[1]),
        f"{name}_acf_largest_lag": int(numpy.argmax(numpy.abs(values[1:])) + 1),
        f"{name}_acf_largest": float(values[1:][numpy.argmax(numpy.abs(values[1:]))]),
        f"{name}_lags_outside_band": len(outside),
        f"{name}_lags_tested": LAGS,
    }
    for lag in JOINT_LAGS:
        numbers[f"{name}_ljung_box_{lag}"] = float(box["lb_stat"][lag])
        numbers[f"{name}_ljung_box_{lag}_p"] = float(box["lb_pvalue"][lag])

    listed = [
        [lag, round(float(values[lag]), 6), round(float(half[lag]), 6)]
        for lag in range(1, LAGS + 1)
    ]
    return numbers, listed


def volatility(days: list[str], returns: numpy.ndarray) -> tuple[dict, list]:
    """The 30-day standard deviation, annualised, over the whole history."""
    rolling = pandas.Series(returns).rolling(WINDOW).std() * numpy.sqrt(YEAR)
    complete = rolling.dropna()
    lowest = int(complete.idxmin())
    highest = int(complete.idxmax())
    numbers = {
        "volatility_window_days": WINDOW,
        "lowest_volatility": float(complete.min()),
        "lowest_volatility_day": days[lowest],
        "highest_volatility": float(complete.max()),
        "highest_volatility_day": days[highest],
        "median_volatility": float(complete.median()),
        "volatility_ratio": float(complete.max() / complete.min()),
    }
    listed = [[days[int(i)], round(float(value), 4)] for i, value in complete.items()]
    return numbers, listed


def distribution(returns: numpy.ndarray, fitted: dict) -> dict:
    """The histogram of returns, with the two laws drawn over the same bins."""
    density, edges = numpy.histogram(returns, bins=61, density=True)
    middles = (edges[:-1] + edges[1:]) / 2
    normal = scipy.stats.norm.pdf(
        middles, loc=returns.mean(), scale=returns.std(ddof=1),
    )
    student = scipy.stats.t.pdf(
        middles,
        fitted["student_t_df"],
        loc=fitted["student_t_loc"],
        scale=fitted["student_t_scale"],
    )
    return {
        "edges": [round(float(edge), 6) for edge in edges],
        "density": [round(float(value), 6) for value in density],
        "normal": [round(float(value), 6) for value in normal],
        "student_t": [round(float(value), 6) for value in student],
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
    rows = daily_price(DATASET_COMMIT, LAST_DAY)
    days, returns = log_returns(rows)
    sizes = numpy.abs(returns)

    extreme_numbers, largest_moves = extremes(days, returns)
    direction_numbers, direction_acf = memory(returns, "returns")
    size_numbers, size_acf = memory(sizes, "absolute_returns")
    volatility_numbers, volatility_series = volatility(days, returns)

    numbers = {
        **shape(returns),
        **tails(returns),
        **extreme_numbers,
        **direction_numbers,
        **size_numbers,
        **volatility_numbers,
    }

    results = write(
        out or HERE / "results.json",
        rows=rows,
        numbers=numbers,
        charts={
            "distribution": distribution(returns, extreme_numbers),
            "acf_returns": direction_acf,
            "acf_absolute_returns": size_acf,
            "volatility_30d": volatility_series,
            "largest_moves": largest_moves,
        },
        # Read from what this file actually imported, not from the pins beside
        # it: the pins say what should be installed, these say what ran.
        libraries={
            "numpy": numpy.__version__,
            "pandas": pandas.__version__,
            "scipy": scipy.__version__,
            "statsmodels": statsmodels.__version__,
        },
        # Every figure here is computed from the daily closes and nothing else.
        price_derived=True,
    )

    meta = results["meta"]
    print(f"{meta['n']} days, {meta['first_day']} to {meta['last_day']}, "
          f"{numbers['n_returns']} returns")
    return 0


if __name__ == "__main__":
    # A stopped analysis is a message, not a traceback. The test keeps the
    # exception, where the traceback is the useful half.
    try:
        status = main()
    except DataProblem as problem:
        raise SystemExit(f"analysis.py: {problem}") from None
    raise SystemExit(status)
