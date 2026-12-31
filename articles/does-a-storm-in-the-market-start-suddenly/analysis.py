"""Does a storm in the market start suddenly? What is computed.

Finds the strongest day of each storm, and compares the week after it with the
week before it. The table in `QUESTION.md`, which was committed before this file
existed, turns that into an answer. The article's text quotes nothing that is
not in the `results.json` this writes.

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
from scipy import stats

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "711116fafa3245283f158f8d7e9fd956a96042e5"
FIRST_DAY = "2017-08-17"
LAST_DAY = "2026-12-30"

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


# --- the method, as QUESTION.md sets it --------------------------------------

LAST_EARLIER_DAY = "2022-12-31"
WEEKS = 13              # the day's own, six before and six after
FROM = 90               # a peak has at least this strength
APART = 10              # and is the strongest of this many days on each side
WEEK = 7
MATTERS = 10            # points
LUCK = 0.05
FEWEST = 20
SAMPLES = 10_000
SEED = 20261231
AROUND = 21             # days of the average storm, on each side
ORDINARY = 50


def measures() -> pandas.DataFrame:
    """How far the price travelled and how much was traded, every day."""
    rows = period([{DAY_FIELD: row["timestamp"], **row}
                   for row in fetch("daily_price.json", DATASET_COMMIT)], FIRST_DAY)
    for field in ("high", "low", "volume"):
        positive(rows, field)
    high, low, volume = (numpy.array([row[field] for row in rows], dtype=float)
                         for field in ("high", "low", "volume"))
    return pandas.DataFrame({"range": numpy.log(high / low), "traded": numpy.log(volume)},
                            index=[row[DAY_FIELD] for row in rows])


def strengths(values: pandas.DataFrame, past_only: bool = False) -> pandas.Series:
    """Each day from 0 to 100, against the same weekday in the weeks around it."""
    parts = []
    for weekday in range(7):
        same = values.iloc[weekday::7]
        parts.append(same.shift(1).rolling(WEEKS).median() if past_only
                     else same.rolling(WEEKS, center=True).median())
    unusual = (values - pandas.concat(parts).sort_index()).dropna()
    return unusual.rank(pct=True).mean(axis=1) * 100


def peaks(strength: pandas.Series, at_least: float = FROM) -> list[int]:
    """The strongest day of each storm, by its place in the days."""
    days = strength.to_numpy()
    found: list[int] = []
    for at in range(APART, len(days) - APART):
        if days[at] < at_least or days[at] < days[at - APART:at + APART + 1].max():
            continue
        # Exactly equal and close together: the first is kept.
        if found and at - found[-1] <= APART:
            continue
        found.append(at)
    return found


def differences(strength: pandas.Series, at: list[int]) -> numpy.ndarray:
    """For each storm, the week after its peak less the week before it."""
    days = strength.to_numpy()
    return numpy.array([days[one + 1:one + 1 + WEEK].mean() - days[one - WEEK:one].mean()
                        for one in at])


def answer(found: dict) -> dict:
    """The first line of the table that fits."""
    median, parts = found["median"], (found["earlier"]["median"], found["later"]["median"])
    if found["storms"] < FEWEST:
        return {"line": 4, "name": "undecided"}
    if median >= MATTERS and min(parts) > 0 and found["p"] < LUCK:
        return {"line": 1, "name": "sudden start, slow end"}
    if median <= -MATTERS and max(parts) < 0 and found["p"] < LUCK:
        return {"line": 2, "name": "slow start, sudden end"}
    if found["low"] > -MATTERS and found["high"] < MATTERS:
        return {"line": 3, "name": "the same on both sides"}
    return {"line": 4, "name": "undecided"}


def judged(strength: pandas.Series, at_least: float = FROM) -> dict:
    """The whole method once, from the strength of each day."""
    at = peaks(strength, at_least)
    each = differences(strength, at)
    earlier = numpy.array([strength.index[one] <= LAST_EARLIER_DAY for one in at])
    drawn = stats.bootstrap(
        (each,), numpy.median, n_resamples=SAMPLES, method="percentile", vectorized=True,
        rng=numpy.random.default_rng(SEED)).confidence_interval
    found = {
        "storms": len(at),
        "median": float(numpy.median(each)),
        "low": float(drawn.low), "high": float(drawn.high),
        "p": float(stats.wilcoxon(each).pvalue),
        "after_is_stronger": float((each > 0).mean()),
    }
    for name, which in (("earlier", earlier), ("later", ~earlier)):
        found[name] = {"storms": int(which.sum()), "median": float(numpy.median(each[which])),
                       "after_is_stronger": float((each[which] > 0).mean())}
    found["answer"] = answer(found)
    return found


# --- reported beside it, deciding nothing ------------------------------------


def average_storm(strength: pandas.Series, at: list[int]) -> list[float]:
    """The average strength on each day around a peak, where the days exist."""
    return [float(numpy.mean([strength.iloc[one + day] for one in at
                              if 0 <= one + day < len(strength)]))
            for day in range(-AROUND, AROUND + 1)]


def lasts(average: list[float]) -> dict:
    """Days on each side that stay at least halfway from ordinary to the peak."""
    halfway = (ORDINARY + average[AROUND]) / 2

    def unbroken(side: list[float]) -> int:
        return next((count for count, one in enumerate(side) if one < halfway), len(side))

    return {"halfway": halfway, "before": unbroken(average[:AROUND][::-1]),
            "after": unbroken(average[AROUND + 1:])}


def after_the_review(strength: pandas.Series, at: list[int], halfway: float) -> dict:
    """What a reader of the draft asked for. It decides nothing."""
    days = strength.to_numpy()
    before, after = (numpy.array([days[one + step] for one in at]) for step in (-1, 1))
    return {
        "day_before": {"median": float(numpy.median(before)),
                       "halfway_or_more": float((before >= halfway).mean())},
        "day_after": {"median": float(numpy.median(after)),
                      "halfway_or_more": float((after >= halfway).mean())},
        # The week after one peak and the week before the next share days.
        "close_pairs": int((numpy.diff(at) < 2 * WEEK + 1).sum()),
        "last_possible_peak": strength.index[-1 - APART],
    }


def measure(values: pandas.DataFrame) -> dict:
    """Every figure of the article."""
    strength = strengths(values)
    at = peaks(strength)
    days = strength.to_numpy()
    average = average_storm(strength, at)
    after = [days[one + 1:one + 1 + WEEK].mean() for one in at]
    bigger = stats.spearmanr(days[at], after)
    each = differences(strength, at)
    return {
        "days": {"n": len(strength), "first": strength.index[0], "last": strength.index[-1]},
        "found": judged(strength),
        "average": {"peak": average[AROUND], "days": average,
                    "week_before": float(numpy.mean(average[AROUND - WEEK:AROUND])),
                    "week_after": float(numpy.mean(average[AROUND + 1:AROUND + 1 + WEEK]))},
        "lasts": lasts(average),
        "after_the_review": after_the_review(strength, at, lasts(average)["halfway"]),
        "stronger_peaks": {"r": float(bigger.statistic), "p": float(bigger.pvalue)},
        "each": [{"peak": strength.index[one], "strength": float(days[one]), "difference": float(gap)}
                 for one, gap in zip(at, each)],
        "other_choices": {
            "range_alone": judged(strengths(values[["range"]])),
            "traded_alone": judged(strengths(values[["traded"]])),
            "from_85": judged(strength, 85),
            "from_95": judged(strength, 95),
            "past_only": judged(strengths(values, past_only=True)),
        },
        "limits": {"from": FROM, "apart": APART, "matters": MATTERS, "weeks": WEEKS},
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
    values = measures()
    numbers = measure(values)
    results = write(
        out or HERE / "results.json",
        rows=[{DAY_FIELD: day} for day in values.index],
        numbers=numbers,
        charts={"storm": {"storms": numbers["found"]["storms"], "ordinary": ORDINARY,
                          "values": numbers["average"]["days"]}},
        libraries={
            "numpy": numpy.__version__,
            "pandas": pandas.__version__,
            "scipy": scipy.__version__,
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
