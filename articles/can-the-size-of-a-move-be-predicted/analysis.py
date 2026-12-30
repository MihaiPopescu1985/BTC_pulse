"""How often a simple rule can tell whether tomorrow's move will be large.

When a day ends, the rule compares the last two weeks with the last year, and
says "large" or "small" for the next day. This counts how often it is right, and
does the same for simpler rules. `QUESTION.md` says why, and what would count as
an answer.

    python analysis.py            # writes results.json
    python analysis.py tried      # the same method on made-up prices

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.
"""

from __future__ import annotations

import json
import platform
import re
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from functools import partial
from pathlib import Path

import numpy
import scipy
from numpy.lib.stride_tricks import sliding_window_view
from scipy.signal import lfilter
from scipy.stats import binom, binomtest

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------

DATASET_COMMIT = "7de86c9f45cab9f3f228eff2127752413365fc8e"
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

YEAR = 364
RECENT = 14
OTHER_LENGTHS = (1, 7, 28, 56)
WILD = 3
ENOUGH = 0.60
CERTAIN = 0.95


def middle_of_last(sizes: numpy.ndarray, days: int) -> numpy.ndarray:
    """The median of the last `days` sizes, at the end of each day before a judged one.

    The first judged day is the one after the first whole year, whatever `days`
    is, and the last value here belongs to the day before the last.
    """
    return numpy.median(sliding_window_view(sizes[YEAR - days:-1], days), axis=1)


def judged(sizes: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
    """The size of each judged day, and the usual size when the day before it ended."""
    return sizes[YEAR:], middle_of_last(sizes, YEAR)


def says_large(sizes: numpy.ndarray, days: int = RECENT) -> numpy.ndarray:
    """The rule: were the last days larger than usual?"""
    return middle_of_last(sizes, days) > middle_of_last(sizes, YEAR)


def says_up(changes: numpy.ndarray, days: int = RECENT) -> numpy.ndarray:
    """The same idea for direction: did the price rise over the last days?"""
    return sliding_window_view(changes[YEAR - days:-1], days).sum(axis=1) > 0


def score(said: numpy.ndarray, happened: numpy.ndarray) -> dict:
    """How often a call was right, and what luck allows on those days.

    `commoner` is what always naming the more common answer gets right. `bar` is
    the share that somebody that good goes above only 5% of the time.
    """
    yes = float(happened.mean())
    commoner = max(yes, 1 - yes)
    return {
        "right": float((said == happened).mean()), "commoner": commoner,
        "bar": float(binom.ppf(CERTAIN, len(happened), commoner) / len(happened)),
        "days": len(happened),
    }


def how_much_larger(said: numpy.ndarray, times_usual: numpy.ndarray) -> dict:
    """The middle size after each call, in times the usual size."""
    large, small = (float(numpy.median(times_usual[days])) for days in (said, ~said))
    return {"large": large, "small": small, "ratio": large / small}


def wild_days(said: numpy.ndarray, times_usual: numpy.ndarray) -> dict:
    """How many of the wild days had been called large, beside how many of all days."""
    wild = times_usual > WILD
    return {
        "days": int(wild.sum()), "called": float(said[wild].mean()),
        "all_called": float(said.mean()),
        "after_large": float(wild[said].mean()), "after_small": float(wild[~said].mean()),
    }


def where_they_differ(said: numpy.ndarray, weekday: numpy.ndarray,
                      large: numpy.ndarray) -> dict:
    """The days on which the rule and the calendar said different things.

    `p` is how often luck alone would split them at least as unevenly, if each
    were as likely to be the right one.
    """
    differ = said != weekday
    days, won = int(differ.sum()), int((said == large)[differ].sum())
    return {"days": days, "rule_right": won, "p": float(binomtest(won, days).pvalue)}


def beside_the_calendar(said: numpy.ndarray, weekday: numpy.ndarray,
                        large: numpy.ndarray) -> dict:
    """Whether the rule knows something the calendar does not.

    `large` is how often a day was large: all such days, those after the rule
    said "large", and those after it said "small".
    """
    same = said == weekday
    every_day = numpy.ones_like(weekday)
    return {
        "large": {
            name: {"days": int(days.sum()), "of_all": float(large[days].mean()),
                   "after_large": float(large[days & said].mean()),
                   "after_small": float(large[days & ~said].mean())}
            for name, days in (("weekdays", weekday), ("weekends", ~weekday),
                               ("every_day", every_day))
        },
        "apart": where_they_differ(said, weekday, large),
        "agree": score(said[same], large[same]),
    }


def one_half(part: slice, said: numpy.ndarray, weekday: numpy.ndarray,
             large: numpy.ndarray) -> dict:
    """The rule in one part of the days, with the calendar beside it."""
    said, weekday, large = said[part], weekday[part], large[part]
    return {**score(said, large), "calendar": float((weekday == large).mean()),
            "apart": where_they_differ(said, weekday, large)}


def answer(right: float, bar: float) -> dict:
    """The line of the table in `QUESTION.md` that fits."""
    if right >= ENOUGH:
        return {"line": 1, "answer": "yes"}
    if right > bar:
        return {"line": 2, "answer": "a little"}
    return {"line": 3, "answer": "no"}


def measure(changes: numpy.ndarray, days: list[str]) -> dict:
    """Everything the article states. `days` has the day of each change."""
    sizes = numpy.abs(changes)
    size, usual = judged(sizes)
    large, said, days = size > usual, says_large(sizes), days[YEAR:]
    half = len(large) // 2
    years = numpy.array([day[:4] for day in days])
    weekday = numpy.array([date.fromisoformat(day).weekday() < 5 for day in days])
    main = score(said, large)
    by_year = {f"year_{year}": score(said[years == year], large[years == year])
               for year in sorted(set(years.tolist()))}
    return {
        "answer": answer(main["right"], main["bar"]),
        "rule": main,
        "rivals": {
            "same_as_today": score(says_large(sizes, 1), large),
            "calendar": score(weekday, large),
        },
        "beside_calendar": beside_the_calendar(said, weekday, large),
        "larger": how_much_larger(said, size / usual),
        "wild": wild_days(said, size / usual),
        "direction": score(says_up(changes), changes[YEAR:] > 0),
        "lengths": {f"days_{many}": score(says_large(sizes, many), large)
                    for many in OTHER_LENGTHS},
        "halves": {
            "first": {**one_half(slice(None, half), said, weekday, large),
                      "last_day": days[half - 1]},
            "second": {**one_half(slice(half, None), said, weekday, large),
                       "first_day": days[half]},
        },
        "years": by_year,
        "years_counted": {
            "all": len(by_year),
            "above_bar": sum(one["right"] > one["bar"] for one in by_year.values()),
            "above_commoner": sum(one["right"] > one["commoner"] for one in by_year.values()),
        },
        "first_day": days[0],
        "rules": {"year": YEAR, "recent": RECENT, "wild": WILD, "enough": ENOUGH},
    }


def drawn(numbers: dict, last: str) -> dict:
    """How often a day was large after each call, as the figure wants it."""
    large = numbers["beside_calendar"]["large"]
    return {
        "of": f"{numbers['first_day']} to {last} (UTC)",
        "kinds": ["after \u201clarge\u201d", "after \u201csmall\u201d"],
        "groups": [[label, [100 * large[name]["after_large"], 100 * large[name]["after_small"]]]
                   for label, name in (("All days", "every_day"), ("Weekdays", "weekdays"),
                                       ("Weekends", "weekends"))],
    }


def made_up(memory: float, falls: float, quiet: float, number: int,
            days: int = 3421) -> tuple:
    """The rule on one set of made-up prices.

    `memory` is how strongly wild stretches come and go, one half fading in 30
    days; `falls` how much calmer the last day is than the first, in logarithms;
    and `quiet` the same for weekends beside weekdays.
    """
    keeps = 0.5 ** (1 / 30)
    random = numpy.random.default_rng([99, number])
    wildness = lfilter([1], [1, -keeps], random.standard_normal(days + 2000))[2000:]
    wildness *= memory * (1 - keeps ** 2) ** 0.5
    wildness -= numpy.linspace(0, falls, days) + quiet * (numpy.arange(days) % 7 >= 5)
    sizes = numpy.abs(numpy.exp(wildness) * random.standard_t(4, days))
    size, usual = judged(sizes)
    said = says_large(sizes)
    main = score(said, size > usual)
    weekday = numpy.arange(YEAR, days) % 7 < 5
    return (main["right"], main["right"] > main["bar"], main["right"] >= ENOUGH,
            how_much_larger(said, size / usual)["ratio"],
            score(weekday, size > usual)["right"])


def tried(sets: int = 400) -> None:
    """The same rule on made-up prices, for a reader who doubts the method."""
    print("prices: right, above the bar, 60% or more, large against small, calendar right")
    with ProcessPoolExecutor(4) as pool:
        for name, *kind in (("no memory", 0, 0, 0), ("no memory, slowly calmer", 0, 0.8, 0),
                            ("no memory, quiet weekends", 0, 0, 0.6), ("weak", 0.3, 0, 0),
                            ("medium", 0.5, 0, 0), ("strong", 0.7, 0, 0)):
            found = list(pool.map(partial(made_up, *kind), range(sets), chunksize=20))
            print(f"{name}:", numpy.mean(found, axis=0).round(3).tolist())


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
    changes = numpy.diff(numpy.log([row["close"] for row in rows]))
    numbers = measure(changes, [row[DAY_FIELD] for row in rows[1:]])
    results = write(
        out or HERE / "results.json",
        rows=rows,
        numbers=numbers,
        charts={"calls": drawn(numbers, rows[-1][DAY_FIELD])},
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
