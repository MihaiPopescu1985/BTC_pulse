"""How many days back should an indicator look? What is computed.

For five properties of the days, how much the last days say about the same
property in the next 28, for seven lengths. The table in `QUESTION.md`, which
was committed before this file existed, turns that into a result for each. The
article's text quotes nothing that is not in the `results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
"""

from __future__ import annotations

import gc
import json
import platform
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import scipy
import statsmodels
from numpy.lib.stride_tricks import sliding_window_view
from scipy import stats
from statsmodels.stats.multitest import multipletests

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "66458b7803e237c222672766af34e73a374e19ba"
FIRST_DAY = "2017-08-17"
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


def period(rows: list[dict]) -> list[dict]:
    """The rows from FIRST_DAY to LAST_DAY, with no day missing."""
    kept = [row for row in until(rows, LAST_DAY) if row[DAY_FIELD] >= FIRST_DAY]
    if kept[0][DAY_FIELD] != FIRST_DAY:
        raise DataProblem(f"{FIRST_DAY} is not in the data")
    consecutive(kept)
    return kept


def daily_rows() -> list[dict]:
    """One row per day: the close and the volume."""
    rows = period(
        [{DAY_FIELD: row["timestamp"], "close": row["close"], "volume": row["volume"]}
         for row in fetch("daily_price.json", DATASET_COMMIT)])
    for field in ("close", "volume"):
        positive(rows, field)
    return rows


# --- analysis ----------------------------------------------------------------

LENGTHS = (7, 14, 21, 28, 49, 91, 182)
# The length each property has now, as whole weeks.
PRESENT = {"wildness": 21, "trading": 21, "straightness": 21, "falls": 21, "turning": 49}
AHEAD = 28
ALSO_AHEAD = (14, 56)
YEAR = 365
# Days in a block that counts as one piece of evidence.
BLOCK = 91
LEVEL = 0.05
# The least gain in agreement that is worth another length.
GAIN = 0.05
FIRST_JUDGED = "2019-02-16"


def changes(close: numpy.ndarray) -> numpy.ndarray:
    """The daily changes, in logarithms. The first day has none."""
    return numpy.concatenate([[numpy.nan], numpy.diff(numpy.log(close))])


def turned(change: numpy.ndarray) -> numpy.ndarray:
    """1 for a day that went the other way than the day before, 0 for one that
    did not. A day with no change keeps the direction before it."""
    direction = numpy.sign(change)
    for day in range(2, len(direction)):
        if direction[day] == 0:
            direction[day] = direction[day - 1]
    out = numpy.full(len(change), numpy.nan)
    out[2:] = direction[2:] != direction[1:-1]
    return out


def over(values: numpy.ndarray, days: int, measure) -> numpy.ndarray:
    """A measure of the last so many days, on every day that has them."""
    out = numpy.full(len(values), numpy.nan)
    out[days - 1:] = measure(sliding_window_view(values, days))
    return out


def properties(rows: list[dict]) -> dict:
    """Each property as a function of how many days it looks back."""
    change = changes(numpy.asarray([row["close"] for row in rows], dtype=float))
    volume = numpy.asarray([row["volume"] for row in rows], dtype=float)
    turns = turned(change)
    return {
        "wildness": lambda days: over(change, days, lambda w: w.std(axis=1, ddof=1)),
        "trading": lambda days: over(volume, days, lambda w: w.mean(axis=1)),
        "straightness": lambda days: over(
            change, days, lambda w: abs(w.sum(axis=1)) / abs(w).sum(axis=1)),
        "falls": lambda days: over(
            change, days, lambda w: (numpy.minimum(w, 0) ** 2).sum(axis=1) / (w ** 2).sum(axis=1)),
        "turning": lambda days: over(turns, days, lambda w: w.mean(axis=1)),
    }


def rank(past: numpy.ndarray, value: float) -> float:
    """On what share of the past the value was lower, in percent."""
    if len(past) != YEAR or numpy.isnan(past).any() or numpy.isnan(value):
        raise DataProblem("a value has no whole year behind it")
    return float(stats.percentileofscore(past, value, kind="mean"))


def ranks_now(values: numpy.ndarray, judged: range) -> numpy.ndarray:
    """Each day's value among those of the year before it."""
    return numpy.asarray([rank(values[day - YEAR:day], values[day]) for day in judged])


def ranks_ahead(values: numpy.ndarray, judged: range, ahead: int) -> numpy.ndarray:
    """The value of the next days, among the spans that had ended by each day."""
    return numpy.asarray([
        rank(values[day - YEAR + 1:day + 1], values[day + ahead]) for day in judged])


def agreement(now: numpy.ndarray, ahead: numpy.ndarray) -> float:
    """The correlation between two series of ranks."""
    return float(numpy.corrcoef(now, ahead)[0, 1])


def parts(now: numpy.ndarray, ahead: numpy.ndarray) -> numpy.ndarray:
    """Each day's part in the agreement. They average to it."""
    a, b, r = stats.zscore(now), stats.zscore(ahead), agreement(now, ahead)
    return r + a * b - r * (a * a + b * b) / 2


def blocks(values: numpy.ndarray) -> numpy.ndarray:
    """The average of each block, counted back from the last day."""
    return values[len(values) % BLOCK:].reshape(-1, BLOCK).mean(axis=1)


def corrected(p_values) -> tuple[list[bool], list[float]]:
    """Which tests pass together, and their p-values corrected for it."""
    passed, p, *_ = multipletests(p_values, alpha=LEVEL, method="holm")
    return [bool(one) for one in passed], [float(one) for one in p]


def cut_elsewhere(part: dict[int, numpy.ndarray]) -> dict:
    """How often the tests of the agreements pass, wherever the blocks are cut.

    Where the first block starts is arbitrary, so every place is tried, by
    leaving out the last days one by one.
    """
    def passes(left_out: int, alternative: str) -> bool:
        cut = numpy.column_stack([blocks(one[:len(one) - left_out]) for one in part.values()])
        # One test for each length, made in a single call because there are many.
        passed, _ = corrected(stats.ttest_1samp(cut, 0, alternative=alternative).pvalue)
        return any(passed)

    # `multipletests` collects garbage on every call, which goes through all that
    # is loaded. Set aside, that takes no time, and nothing computed changes.
    gc.freeze()
    try:
        return {
            "places": BLOCK,
            "above_zero": sum(passes(day, "greater") for day in range(BLOCK)),
            "not_zero": sum(passes(day, "two-sided") for day in range(BLOCK)),
        }
    finally:
        gc.unfreeze()


def result(lengths: dict[int, dict], present: int) -> dict:
    """The first line of the table in QUESTION.md that fits."""
    if not any(one["above_zero"] for one in lengths.values()):
        return {"line": 1, "name": "cannot be measured", "days": present}
    now = lengths[present]
    better = [
        days for days, one in lengths.items()
        if days != present
        and one["differs"] and one["agreement"] > now["agreement"]
        and one["agreement"] - now["agreement"] >= GAIN
        and one["first_half"] > now["first_half"] and one["second_half"] > now["second_half"]
    ]
    if better:
        # The highest agreement, and the shorter of two that are equal.
        chosen = max(better, key=lambda days: (lengths[days]["agreement"], -days))
        return {"line": 2, "name": "change", "days": chosen}
    return {"line": 3, "name": "keep", "days": present}


def one_property(value, present: int, judged: range) -> dict:
    """Every length of one property, and what follows from them."""
    now = {days: ranks_now(value(days), judged) for days in LENGTHS}
    ahead = ranks_ahead(value(AHEAD), judged, AHEAD)
    part = {days: parts(now[days], ahead) for days in LENGTHS}

    above, p_above = corrected([
        stats.ttest_1samp(blocks(part[days]), 0, alternative="greater").pvalue
        for days in LENGTHS])
    _, p_not_zero = corrected([
        stats.ttest_1samp(blocks(part[days]), 0).pvalue for days in LENGTHS])
    others = [days for days in LENGTHS if days != present]
    differs, p_differs = corrected([
        stats.ttest_1samp(blocks(part[days] - part[present]), 0).pvalue for days in others])

    middle = len(judged) // 2
    lengths = {
        days: {
            "agreement": agreement(now[days], ahead),
            "above_zero": above[k], "p_above_zero": p_above[k],
            # In either direction, which the rules did not ask.
            "p_not_zero": p_not_zero[k],
            "first_half": agreement(now[days][:middle], ahead[:middle]),
            "second_half": agreement(now[days][middle:], ahead[middle:]),
        } for k, days in enumerate(LENGTHS)
    }
    for k, days in enumerate(others):
        lengths[days] |= {"differs": differs[k], "p_differs": p_differs[k]}

    also = {}
    for horizon in ALSO_AHEAD:
        values = value(horizon)
        # The last days do not have the longer span after them yet.
        some = range(judged.start, min(judged.stop, len(values) - horizon))
        later = ranks_ahead(values, some, horizon)
        also[f"days_{horizon}"] = {
            f"days_{days}": agreement(now[days][:len(some)], later) for days in LENGTHS}

    def best(which: str) -> int:
        return max(LENGTHS, key=lambda days: (lengths[days][which], -days))

    return {
        "present": present,
        "lengths": {f"days_{days}": one for days, one in lengths.items()},
        "best": {which: best(which) for which in ("agreement", "first_half", "second_half")},
        "also_ahead": also,
        "cut_elsewhere": cut_elsewhere(part),
        "result": result(lengths, present),
    }


def measure(rows: list[dict]) -> dict:
    """Every figure the article may quote."""
    days = [row[DAY_FIELD] for row in rows]
    judged = range(days.index(FIRST_JUDGED), len(rows) - AHEAD)
    measured = {name: one_property(value, PRESENT[name], judged)
                for name, value in properties(rows).items()}
    return {
        "judged": {"days": len(judged), "first": days[judged[0]], "last": days[judged[-1]],
                   "blocks": len(judged) // BLOCK,
                   "second_half_from": days[judged[len(judged) // 2]]},
        "ahead": AHEAD,
        "gain": GAIN,
        "properties": measured,
        "changed": sum(one["result"]["name"] == "change" for one in measured.values()),
    }


def agreements(numbers: dict) -> dict:
    """The agreement of every length, as the article's figure draws them."""
    judged = numbers["judged"]
    names = {"trading": "Trading", "wildness": "Wildness", "falls": "Falls",
             "turning": "Turning", "straightness": "Straightness"}
    return {
        "of": f"the last days with the next {numbers['ahead']}, "
              f"{judged['first']} to {judged['last']} (UTC)",
        "lengths": list(LENGTHS),
        "groups": [
            [name, [numbers["properties"][key]["lengths"][f"days_{days}"]["agreement"]
                    for days in LENGTHS], PRESENT[key]]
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
        charts={"agreement": agreements(numbers)},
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
