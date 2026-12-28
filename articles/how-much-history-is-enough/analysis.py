"""How much history is enough? What is computed.

Seven lengths of past prices, each measured against the year that followed it.
Which length is enough is decided by the table in `QUESTION.md`, which was
committed before this file existed. The article's text quotes nothing that is
not in the `results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py          writes results.json
    python analysis.py tried    prints how often the method errs on made-up prices
"""

from __future__ import annotations

import json
import math
import platform
import re
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy
import scipy
from scipy import signal, stats

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the dataset is read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6"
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

# What is described: the 364 days after a starting day.
YEAR = 364
# How much history, in days, shortest first. None is everything there is.
LENGTHS = {"7": 7, "28": 28, "91": 91, "182": 182, "364": 364, "728": 728, "everything": None}
# The same lengths as a reader would say them.
SPOKEN = dict(zip(LENGTHS, ("1 week", "4 weeks", "13 weeks", "26 weeks", "52 weeks",
                            "104 weeks", "everything"), strict=True))
# The starting days: how many, and how many days apart.
STARTS, APART = 78, 28
# They are cut into this many groups, and each is left out once.
GROUPS = 6
# A longer history has to be better by more than this to be worth having.
WORTH = 0.02
# Above this, a history describes the next year badly.
BAD = 0.10
# The share of days that are worse than a bad day.
WORST = 0.05
# The shortest history a bad day is read from.
BAD_DAY_FROM = 91
# Other limits than WORTH, to see what the answer owes to it.
STRICTER, LOOSER = 0.01, 0.03
# How often the prices in which nothing changes are made up, for the gap left by luck.
LUCK_TRIES = 10
# The same for prices whose calm and wild stretches come and go, which vary more.
STRETCH_TRIES = 20


def changes(rows: list[dict]) -> numpy.ndarray:
    """Each day's change, from the close before it to its own."""
    return numpy.diff(numpy.log(numpy.asarray([row["close"] for row in rows], dtype=float)))


def starts(days: int) -> list[int]:
    """Where each following year begins. The last one ends with the data."""
    last = days - YEAR
    return [last - APART * back for back in reversed(range(STARTS))]


def history(change: numpy.ndarray, start: int, length: int | None) -> numpy.ndarray:
    """The days before `start`: the last `length` of them, or all."""
    if length is None:
        return change[:start]
    if length > start:
        raise DataProblem(f"{length} days of history do not fit before day {start}")
    return change[start - length:start]


def gap(before: numpy.ndarray, after: numpy.ndarray) -> float:
    """The largest difference between the shares of days below any size of change."""
    # The method only changes the p-value, which is not used.
    return float(stats.ks_2samp(before, after, method="asymp").statistic)


def gaps(change: numpy.ndarray) -> numpy.ndarray:
    """One row for each starting day, one column for each length."""
    return numpy.asarray([
        [gap(history(change, start, length), change[start:start + YEAR])
         for length in LENGTHS.values()]
        for start in starts(len(change))
    ])


def enough(means: numpy.ndarray, worth: float = WORTH) -> int:
    """The shortest length that no longer one beats by more than `worth`."""
    return next(k for k in range(len(means)) if means[k] - means[k:].min() <= worth)


def left_out(measured: numpy.ndarray) -> list[numpy.ndarray]:
    """The mean gaps without each group of starting days in turn."""
    group = numpy.repeat(numpy.arange(GROUPS), STARTS // GROUPS)
    return [numpy.mean(measured[group != one], axis=0) for one in range(GROUPS)]


def answer(full: numpy.ndarray, without: list[numpy.ndarray]) -> dict:
    """The first line of the table in QUESTION.md that fits."""
    bad = [bool(means.min() > BAD) for means in (full, *without)]
    found = enough(full)
    if all(bad):
        return {"line": 1, "answer": "no length is enough"}
    if any(bad) or max(abs(enough(means) - found) for means in without) > 1:
        return {"line": 2, "answer": "undecided"}
    if found == len(full) - 1:
        return {"line": 3, "answer": "there is not enough yet"}
    return {"line": 4, "answer": "about that length"}


def by_length(means: numpy.ndarray) -> dict:
    """The mean gaps under the names of their lengths, and which is enough."""
    names = list(LENGTHS)
    return {
        "gaps": dict(zip(names, map(float, means), strict=True)),
        "enough": names[enough(means)],
        "enough_spoken": SPOKEN[names[enough(means)]],
        "smallest": float(means.min()),
        "smallest_at": names[int(means.argmin())],
    }


def bad_days(change: numpy.ndarray) -> dict:
    """What a bad day looked like in each history, and how many of the next days were worse."""
    found = {}
    for name, length in LENGTHS.items():
        if length is not None and length < BAD_DAY_FROM:
            continue
        limits = numpy.asarray([
            numpy.quantile(history(change, start, length), WORST) for start in starts(len(change))])
        worse = numpy.asarray([
            numpy.mean(change[start:start + YEAR] < limit)
            for start, limit in zip(starts(len(change)), limits, strict=True)])
        found[name] = {
            "bad_day": float(numpy.mean(limits)),
            "fall": -float(numpy.mean(limits)),
            "worse": float(numpy.mean(worse)),
            "least_worse": float(worse.min()),
            "most_worse": float(worse.max()),
        }
    return found


def bad_day_by_year(change: numpy.ndarray) -> list[float]:
    """The fall that only 5% of the days went beyond, in each whole year from the first day."""
    whole = len(change) // YEAR
    each = change[:whole * YEAR].reshape(whole, YEAR)
    return [-float(limit) for limit in numpy.quantile(each, WORST, axis=1)]


def growing(change: numpy.ndarray) -> dict:
    """The distribution of the first days, as shares of days by the size of their change."""
    edges = numpy.asarray([-0.05, -0.02, -0.005, 0.005, 0.02, 0.05])
    names = ["fell_5_or_more", "fell_2_to_5", "fell_half_to_2", "about_the_same",
             "rose_half_to_2", "rose_2_to_5", "rose_5_or_more"]
    found = {}
    for name, days in (("7", 7), ("91", 91), ("364", 364), ("everything", len(change))):
        counted, _ = numpy.histogram(change[:days], bins=[-numpy.inf, *edges, numpy.inf])
        found[name] = {
            "days": days, **{box: int(n) / days for box, n in zip(names, counted, strict=True)}}
    return found


def luck(days: int) -> dict:
    """The mean gaps when nothing changes, which luck alone leaves.

    The gap depends only on the order of the sizes, so any distribution that
    stays the same gives these.
    """
    random = numpy.random.default_rng(1)
    measured = [gaps(random.standard_normal(days)).mean(axis=0) for _ in range(LUCK_TRIES)]
    return {"tries": LUCK_TRIES, **by_length(numpy.mean(measured, axis=0))}


def stretches(days: int) -> dict:
    """The mean gaps when calm and wild stretches come and go, and nothing changes for good."""
    random = numpy.random.default_rng(2)
    measured = [gaps(made_up(60, days, random)).mean(axis=0) for _ in range(STRETCH_TRIES)]
    means = numpy.mean(measured, axis=0)
    return {"tries": STRETCH_TRIES, **by_length(means),
            "points": {name: 100 * float(mean) for name, mean in zip(LENGTHS, means, strict=True)}}


def in_points(means: numpy.ndarray, by_luck: dict) -> dict:
    """The gaps as the article says them: 10 points are 10 days in 100."""
    found = enough(means)
    return {
        "gaps": {name: 100 * float(mean) for name, mean in zip(LENGTHS, means, strict=True)},
        "luck": {name: 100 * share for name, share in by_luck.items()},
        "more_helps_by": 100 * float(means[found] - means[found:].min()),
        "shorter_is_worse_by": 100 * float(means[found - 1] - means.min()),
    }


def lengths(numbers: dict) -> dict:
    """The mean gaps and what luck leaves of them, as the article's figure draws them."""
    names = [*list(SPOKEN.values())[:-1], "All days"]
    first, last = numbers["starts"]["first"], numbers["starts"]["last"]
    return {
        "of": f"gap between a history and the 364 days after it, over {STARTS} starting days, "
              f"{first} to {last} (UTC)",
        "groups": [[name, share] for name, share in
                   zip(names, numbers["gaps"].values(), strict=True)],
        "line": list(numbers["luck"]["gaps"].values()),
    }


def measure(rows: list[dict]) -> dict:
    """Every figure the article may quote."""
    change = changes(rows)
    first = starts(len(change))
    days = [row[DAY_FIELD] for row in rows[1:]]
    measured = gaps(change)
    full, without = numpy.mean(measured, axis=0), left_out(measured)
    size = STARTS // GROUPS
    names, by_luck = list(LENGTHS), luck(len(change))
    moved = [names[enough(means)] for means in without]
    return {
        "starts": {"count": STARTS, "first": days[first[0]], "last": days[first[-1]],
                   "least_history": first[0], "most_history": first[-1]},
        "limits": {"worth": WORTH, "bad": BAD},
        **by_length(full),
        "points": in_points(full, by_luck["gaps"]),
        "verdict": answer(full, without),
        "other_limits": {"stricter": SPOKEN[names[enough(full, STRICTER)]],
                         "looser": SPOKEN[names[enough(full, LOOSER)]]},
        "without_one_enough": {name: moved.count(name) for name in names if name in moved},
        "without_one": [
            {"first_start": days[first[k * size]], "last_start": days[first[(k + 1) * size - 1]],
             **by_length(means)}
            for k, means in enumerate(without)],
        "groups": [
            {"first_start": days[first[k * size]], "last_start": days[first[(k + 1) * size - 1]],
             **by_length(numpy.mean(measured[k * size:(k + 1) * size], axis=0)),
             "points": {name: 100 * float(share) for name, share in zip(
                 names, numpy.mean(measured[k * size:(k + 1) * size], axis=0), strict=True)}}
            for k in range(GROUPS)],
        "old_history": {"worse_by": float(full[-1] - full.min()),
                        "hurts": bool(full[-1] - full.min() > WORTH)},
        "bad_days": bad_days(change),
        "bad_day_by_year": bad_day_by_year(change),
        "growing": growing(change),
        "luck": by_luck,
        "stretches": stretches(len(change)),
    }


# --- the method on made-up prices --------------------------------------------
# How often the method errs is printed and not written: it takes most of a
# minute, and reads no real price.

MADE_UP = {"nothing changes": None, "stretches half fade in two months": 60,
           "stretches half fade in a year": 364}


def made_up(fades: int | None, days: int, random: numpy.random.Generator) -> numpy.ndarray:
    """Daily changes whose wildness comes and goes, a stretch half fading in `fades` days."""
    if fades is None:
        return random.standard_t(4, days)
    keep, settle, spread = 0.5 ** (1 / fades), 3000, 0.5
    noise = random.standard_normal(days + settle)
    stretches = signal.lfilter([math.sqrt(1 - keep ** 2)], [1, -keep], noise)[settle:]
    return numpy.exp(spread * stretches) * random.standard_t(6, days)


def one_try(task: tuple[int | None, int]) -> str:
    """The answer the method gives to one set of made-up prices."""
    fades, seed = task
    measured = gaps(made_up(fades, 3419, numpy.random.default_rng(seed)))
    full = numpy.mean(measured, axis=0)
    line = answer(full, left_out(measured))["line"]
    return {1: "no length", 2: "undecided"}.get(line, list(LENGTHS)[enough(full)])


def tried(tries: int = 100) -> None:
    """How often each answer comes out, for each kind of made-up prices."""
    with ProcessPoolExecutor(max_workers=6) as pool:
        for name, fades in MADE_UP.items():
            answers = list(pool.map(one_try, [(fades, seed) for seed in range(tries)], chunksize=5))
            shares = {found: answers.count(found) / tries
                      for found in (*LENGTHS, "no length", "undecided")}
            print(name, {found: share for found, share in shares.items() if share})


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
    numbers = measure(rows)
    results = write(
        out or HERE / "results.json",
        # The first row only lends its close to the first change.
        rows=rows[1:],
        numbers=numbers,
        charts={"lengths": lengths(numbers)},
        libraries={"numpy": numpy.__version__, "scipy": scipy.__version__},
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
