"""How often a prediction of Bitcoin's direction must be right to be worth it.

Makes up predictors that are right a chosen share of the time, lets them hold
bitcoin or nothing on the real prices, and finds the share at which nearly all
of them end with more than somebody who only held. `QUESTION.md` says why, and
what would count as an answer.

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
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import numpy
import scipy
from scipy.stats import binom

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------

DATASET_COMMIT = "e82a2370c4dc6071ec06554425435e76c8d6ae0e"
LAST_DAY = "2026-12-28"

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

# Divides into whole weeks and whole stretches of 28 days.
DAYS = 3416
AHEAD = (1, 7, 28)

# How far the chance of being right moves from its average, from the smallest
# move to the largest.
KINDS = {"small": -0.2, "even": 0.0, "large": 0.2}

# Other distances from the average, to see how much the choice above matters.
OTHER_LEANS = {"points_10": 0.1, "points_30": 0.3}

COST = 0.001
OTHER_COSTS = {"none": 0.0, "high": 0.003}
PREDICTORS = 10_000
AT_ONCE = 1_000
MOST = 0.95
ASKED = 70


def periods(changes: numpy.ndarray, ahead: int, start: int = 0) -> numpy.ndarray:
    """The change over each stretch of `ahead` days, none overlapping."""
    whole = (len(changes) - start) // ahead * ahead
    return changes[start:start + whole].reshape(-1, ahead).sum(axis=1)


def chances(moves: numpy.ndarray, share: int, lean: float) -> numpy.ndarray:
    """How likely a predictor right `share`% of the time is right on each period."""
    rank = numpy.abs(moves).argsort(kind="stable").argsort(kind="stable")
    return numpy.clip(share / 100 + lean * (2 * rank / (len(moves) - 1) - 1), 0, 1)


def earned(moves: numpy.ndarray, right: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
    """What each predictor's holding earned before costs, and how often it traded.

    One row for each predictor. It starts with no bitcoin, holds after "up" and
    holds none after "down".
    """
    holds = right == (moves > 0)
    trades = holds[:, 0].astype(int) + (holds[:, 1:] != holds[:, :-1]).sum(axis=1)
    return holds @ moves, trades


def outcomes(moves: numpy.ndarray, share: int, lean: float, seed: list[int], size: int) -> tuple:
    """What `size` predictors right `share`% of the time earned and traded.

    The same luck is used at every share, so that a higher share only adds
    periods that are right.
    """
    luck = numpy.random.default_rng(seed)
    chance = chances(moves, share, lean)
    parts = [earned(moves, luck.random((AT_ONCE, len(moves))) < chance)
             for _ in range(size // AT_ONCE)]
    return tuple(numpy.concatenate(part) for part in zip(*parts))


def ahead_of_holding(moves: numpy.ndarray, outcome: tuple, cost: float) -> float:
    """The share of the predictors that end with more than the rival."""
    gain, trades = outcome
    fee = numpy.log(1 - cost)
    return float(numpy.mean(gain + trades * fee > moves.sum() + fee))


def needed_share(ahead: Callable[[int], float], most: float = MOST) -> int:
    """The smallest whole percentage from 50 at which `most` of them are ahead.

    `ahead` gives the share of predictors ahead of the rival at a percentage.
    """
    low, high = 49, 100
    while high - low > 1:
        middle = (low + high) // 2
        if ahead(middle) >= most:
            high = middle
        else:
            low = middle
    return high


def crowd(moves: numpy.ndarray, lean: float, seed: list[int], size: int = PREDICTORS) -> Callable:
    """The share of predictors with one lean that beat the rival, at any share right."""
    known = {}

    def ahead(share: int, cost: float = COST) -> float:
        if share not in known:
            known[share] = outcomes(moves, share, lean, seed, size)
        return ahead_of_holding(moves, known[share], cost)

    return ahead


def behind(moves: numpy.ndarray, lean: float, seed: list[int]) -> dict:
    """How often the predictors that did not beat the rival turned out right.

    Their chance is the share asked about. The luck is the one `outcomes` uses,
    so these are the same predictors.
    """
    luck = numpy.random.default_rng(seed)
    chance = chances(moves, ASKED, lean)
    fee = numpy.log(1 - COST)
    scores = []
    for _ in range(PREDICTORS // AT_ONCE):
        right = luck.random((AT_ONCE, len(moves))) < chance
        gain, trades = earned(moves, right)
        scores.append(right.mean(axis=1)[gain + trades * fee <= moves.sum() + fee])
    score = numpy.concatenate(scores)
    return {"right": float(score.mean()), "reached": float(numpy.mean(score >= ASKED / 100))}


def count_enough(needed: dict) -> int:
    """In how many of the cases the share asked about is enough."""
    return sum(share <= ASKED for kinds in needed.values() for share in kinds.values())


def answer(needed: list[int]) -> dict:
    """The line of the table in `QUESTION.md` that fits."""
    enough = [share <= ASKED for share in needed]
    if all(enough):
        return {"line": 1, "answer": "yes"}
    if not any(enough):
        return {"line": 2, "answer": "no"}
    return {"line": 3, "answer": "it depends"}


def luck(moves: numpy.ndarray) -> dict:
    """The share right that only 5% of predictors without skill go above."""
    up = float(numpy.mean(moves > 0))
    rate = max(up, 1 - up)
    count = len(moves)
    return {
        "periods": count, "up": up, "simple": rate,
        "bar": float(binom.ppf(MOST, count, rate) / count),
    }


def measure(changes: numpy.ndarray) -> dict:
    """Everything the article states."""
    half = len(changes) // 2
    needed, at_asked, costs, halves, starts, by_luck, size = {}, {}, {}, {}, {}, {}, {}
    by_half, leans = {}, {name: {} for name in OTHER_LEANS}
    for ahead in AHEAD:
        name, moves = f"days_{ahead}", periods(changes, ahead)
        by_luck[name] = luck(moves)
        size[name] = float(numpy.abs(numpy.expm1(moves)).mean())
        needed[name], at_asked[name], halves[name], starts[name] = {}, {}, {}, {}
        by_half[name] = {}
        costs[name] = {cost: {} for cost in OTHER_COSTS}
        for number, (kind, lean) in enumerate(KINDS.items()):
            ahead_at = crowd(moves, lean, [ahead, number])
            needed[name][kind] = needed_share(ahead_at)
            at_asked[name][kind] = ahead_at(ASKED)
            by_half[name][kind] = needed_share(ahead_at, 0.5)
            for cost, rate in OTHER_COSTS.items():
                costs[name][cost][kind] = needed_share(lambda share: ahead_at(share, rate))
            halves[name][kind] = [
                needed_share(crowd(periods(part, ahead), lean, [ahead, number, 1 + which]))
                for which, part in enumerate((changes[:half], changes[half:]))
            ]
            if ahead > 1:
                found = [needed_share(crowd(periods(changes, ahead, start), lean,
                                            [ahead, number, 10 + start]))
                         for start in range(ahead)]
                starts[name][kind] = {"lowest": min(found), "highest": max(found)}
        for which, lean in OTHER_LEANS.items():
            leans[which][name] = needed_share(crowd(moves, -lean, [ahead, 0]))
    flat = [share for kinds in needed.values() for share in kinds.values()]
    return {
        "answer": answer(flat),
        "needed": needed,
        "lowest_needed": min(flat), "highest_needed": max(flat),
        "enough_count": count_enough(needed),
        "enough_counts": {
            "no_cost": count_enough({name: found["none"] for name, found in costs.items()}),
            "high_cost": count_enough({name: found["high"] for name, found in costs.items()}),
            "first_half": count_enough({name: {kind: both[0] for kind, both in kinds.items()}
                                        for name, kinds in halves.items()}),
            "second_half": count_enough({name: {kind: both[1] for kind, both in kinds.items()}
                                         for name, kinds in halves.items()}),
        },
        "half_ahead": {
            "needed": by_half,
            "highest": max(share for kinds in by_half.values() for share in kinds.values()),
        },
        "small_by_lean": leans,
        "behind": behind(periods(changes, 28), KINDS["small"], [28, 0]),
        "at_70": at_asked,
        "costs": costs,
        "halves": halves,
        "starts": {name: found for name, found in starts.items() if found},
        "luck": by_luck,
        "mean_move": size,
        "grew": {
            "whole": float(numpy.exp(changes.sum())),
            "first_half": float(numpy.exp(changes[:half].sum())),
            "second_half": float(numpy.exp(changes[half:].sum())),
        },
        "rules": {"asked": ASKED, "cost": COST, "high_cost": OTHER_COSTS["high"],
                  "lean": KINDS["large"], "lean_points": round(KINDS["large"] * 100),
                  "most": MOST,
                  "predictors": PREDICTORS},
    }


def drawn(numbers: dict, first: str, last: str) -> dict:
    """The nine needed shares, as the figure wants them."""
    return {
        "of": f"periods to be right on so that 95% beat holding, {first} to {last} (UTC)",
        "asked": ASKED, "least": 50,
        "kinds": ["better on large moves", "the same on all", "better on small moves"],
        "groups": [
            [f"{ahead} day{'s' if ahead > 1 else ''}",
             [numbers["needed"][f"days_{ahead}"][kind] for kind in ("large", "even", "small")]]
            for ahead in AHEAD
        ],
    }


def tried(sets: int = 10, size: int = 1_000) -> None:
    """The needed shares on made-up prices, for a reader who doubts the method."""
    for name, growth in (("no rise", 1), ("ten times higher", 10)):
        found = []
        for number in range(sets):
            made = numpy.random.default_rng([99, number]).standard_t(3, DAYS) * 0.035 / 3 ** 0.5
            changes = made - made.mean() + numpy.log(growth) / DAYS
            found.append([needed_share(crowd(periods(changes, ahead), lean, [number, ahead], size))
                          for ahead in AHEAD for lean in KINDS.values()])
        print(name, numpy.median(found, axis=0).reshape(len(AHEAD), -1).tolist())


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
    rows = daily_price(DATASET_COMMIT, LAST_DAY)[-DAYS - 1:]
    changes = numpy.diff(numpy.log([row["close"] for row in rows]))
    numbers = measure(changes)
    results = write(
        out or HERE / "results.json",
        # The first row only lends its close to the first change.
        rows=rows[1:],
        numbers=numbers,
        charts={"needed": drawn(numbers, rows[1][DAY_FIELD], rows[-1][DAY_FIELD])},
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
