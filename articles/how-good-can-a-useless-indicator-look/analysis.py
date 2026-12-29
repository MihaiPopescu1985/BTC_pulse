"""How good the best of many useless indicators looks, and what it does next.

Makes indicators out of random numbers, lets each one hold bitcoin or nothing on
the real prices, keeps the one that ends with the most money, and follows it
through the years that were not searched. `QUESTION.md` says why, and what would
count as an answer.

    python analysis.py            # writes results.json
    python analysis.py tried      # the same method on made-up prices

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.
"""

from __future__ import annotations

import json
import os
import platform
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

# The searches run side by side already. More threads inside each of them only
# wait for one another, and the run takes twice as long.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy
import scipy
from scipy.signal import lfilter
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

DAYS = 3416
HALF = DAYS // 2

# How much of a day's value is left in the next one.
KINDS = {"jumpy": 0.0, "slow": 0.95}

COST = 0.001
OTHER_COSTS = {"none": 0.0, "little_more": 0.0015, "high": 0.003}
INDICATORS = 1_000
TRIES = (1, 10, 100, INDICATORS)
SEARCHES = 500
MOST = 0.95
AT_ONCE = 4


def useless(random: numpy.random.Generator, keeps: float, days: int) -> numpy.ndarray:
    """Indicators that know nothing of the price, one in each row.

    Every value is spread alike, the first as much as the last, whatever a kind
    keeps from the day before.
    """
    new = random.standard_normal((INDICATORS, days))
    if not keeps:
        return new
    new[:, 1:] *= (1 - keeps ** 2) ** 0.5
    return lfilter([1], [1, -keeps], new, axis=1)


def traded(holds: numpy.ndarray, moves: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
    """What holding on the days marked earned before costs, and how many trades it took.

    One row for each indicator. It starts with no bitcoin.
    """
    trades = holds[:, 0].astype(int) + (holds[:, 1:] != holds[:, :-1]).sum(axis=1)
    return holds @ moves, trades


def against_holding(outcome: tuple, moves: numpy.ndarray, cost: float = COST) -> numpy.ndarray:
    """Each indicator's money at the end, for one unit of the rival's.

    Every purchase and sale is paid for, and the rival pays for its one purchase.
    """
    earned, trades = outcome
    fee = numpy.log(1 - cost)
    return numpy.exp(earned + trades * fee - (moves.sum() + fee))


def share_right(holds: numpy.ndarray, moves: numpy.ndarray) -> numpy.ndarray:
    """How often each indicator said the direction the price then took."""
    return (holds == (moves > 0)).mean(axis=1)


def bar(moves: numpy.ndarray, tries: int = 1, chance: float | None = None) -> float:
    """The share right that the luckiest of `tries` goes above 5% of the time.

    Each is right with `chance` on every day. Left out, it is the share of days
    that always saying the commoner direction gets right, which is more than a
    coin's half and so makes a harder bar.
    """
    up = float(numpy.mean(moves > 0))
    chance = max(up, 1 - up) if chance is None else chance
    return float(binom.ppf(MOST ** (1 / tries), len(moves), chance) / len(moves))


def move_when_right(holds: numpy.ndarray, moves: numpy.ndarray) -> list[float]:
    """How far the price moved on the days one indicator was right, and on the others."""
    right = holds == (moves > 0)
    size = numpy.abs(numpy.expm1(moves))
    return [size[right].mean(), size[~right].mean()]


def search(changes: numpy.ndarray, keeps: float, seed: list[int]) -> dict:
    """One search: the best of the first 1, 10, 100 and 1,000 indicators.

    The best has the most money at the end of the first half. `after` is what
    each of those does in the second half. `costs` is the best when trading
    costs something else, chosen again, and `swapped` the one the second half
    would have chosen.
    """
    holds = useless(numpy.random.default_rng(seed), keeps, len(changes)) > 0
    half = len(changes) // 2
    parts = {"searched": slice(None, half), "after": slice(half, None)}
    outcome = {name: traded(holds[:, part], changes[part]) for name, part in parts.items()}
    money = {name: against_holding(outcome[name], changes[part]) for name, part in parts.items()}
    right = {name: share_right(holds[:, part], changes[part]) for name, part in parts.items()}
    best = [int(money["searched"][:tries].argmax()) for tries in TRIES]
    other, winner = int(money["after"].argmax()), best[-1]
    return {
        "costs": {name: against_holding(outcome["searched"], changes[:half], cost).max()
                  for name, cost in OTHER_COSTS.items()},
        "after_free": against_holding(outcome["after"], changes[half:], 0)[winner],
        "trades": outcome["searched"][1][winner],
        "moved": move_when_right(holds[winner, :half], changes[:half]),
        "swapped": [money["after"][other], money["searched"][other]],
        **{name: {"money": money[name][best], "right": right[name][best]} for name in parts},
        "any_ahead": {name: float(numpy.mean(money[name] > 1)) for name in parts},
    }


def summary(money: numpy.ndarray, right: numpy.ndarray, luck: float, coin: float) -> dict:
    """What the best indicators of all the searches have in common."""
    ahead, lucky = money > 1, right > luck
    return {
        "money": float(numpy.median(money)), "right": float(numpy.median(right)),
        "ahead": float(ahead.mean()), "above_luck": float(lucky.mean()),
        "both": float((ahead & lucky).mean()),
        "both_by_a_coin": float((ahead & (right > coin)).mean()),
    }


def ahead_of_one(money: list[float]) -> dict:
    """The middle value, and how often it is more than the rival's one."""
    return {"money": float(numpy.median(money)), "ahead": float(numpy.mean(numpy.array(money) > 1))}


def searches(changes: numpy.ndarray, kind: str, many: int = SEARCHES, seed: int = 0) -> dict:
    """The same search `many` times, each with indicators of its own."""
    number = list(KINDS).index(kind)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(
            lambda one: search(changes, KINDS[kind], [seed, number, one]), range(many)))
    half = len(changes) // 2
    result = {}
    for name, part in (("searched", changes[:half]), ("after", changes[half:])):
        money = numpy.array([one[name]["money"] for one in found])
        right = numpy.array([one[name]["right"] for one in found])
        result[name] = {
            f"best_of_{tries}": summary(money[:, at], right[:, at], bar(part), bar(part, 1, 0.5))
            for at, tries in enumerate(TRIES)
        }
        result[name]["any_ahead"] = float(numpy.mean([one["any_ahead"][name] for one in found]))
    result["costs"] = {name: ahead_of_one([one["costs"][name] for one in found])
                       for name in OTHER_COSTS}
    result["after_free"] = float(numpy.median([one["after_free"] for one in found]))
    result["trades"] = float(numpy.median([one["trades"] for one in found]))
    result["moved"] = dict(zip(
        ("right", "wrong"), numpy.median([one["moved"] for one in found], axis=0).tolist()))
    result["swapped"] = {
        "searched": ahead_of_one([one["swapped"][0] for one in found]),
        "other_years": ahead_of_one([one["swapped"][1] for one in found]),
    }
    return result


def answer(ahead: list[float]) -> dict:
    """The line of the table in `QUESTION.md` that fits."""
    if all(share >= MOST for share in ahead):
        return {"line": 1, "answer": "yes"}
    if all(share <= 1 - MOST for share in ahead):
        return {"line": 2, "answer": "no"}
    return {"line": 3, "answer": "it depends"}


def part_of(moves: numpy.ndarray) -> dict:
    """What the price did in one part, and what luck allows there."""
    return {
        "days": len(moves), "grew": float(numpy.exp(moves.sum())),
        "up": float(numpy.mean(moves > 0)),
        "bars": {f"tries_{tries}": bar(moves, tries) for tries in TRIES},
        "coin_bars": {f"tries_{tries}": bar(moves, tries, 0.5) for tries in TRIES},
    }


def measure(changes: numpy.ndarray) -> dict:
    """Everything the article states."""
    kinds = {kind: searches(changes, kind) for kind in KINDS}
    best = f"best_of_{INDICATORS}"
    return {
        "answer": answer([found["searched"][best]["ahead"] for found in kinds.values()]),
        "kinds": kinds,
        "parts": {"searched": part_of(changes[:HALF]), "after": part_of(changes[HALF:])},
        "rules": {"cost": COST, "high_cost": OTHER_COSTS["high"],
                  "little_more": OTHER_COSTS["little_more"], "indicators": INDICATORS,
                  "keeps": KINDS["slow"], "most": MOST, "searches": SEARCHES},
    }


def drawn(numbers: dict, first: str, last: str) -> dict:
    """The money of the best indicators, as the figure wants it."""
    def row(part: str, tries: int) -> list[float]:
        return [found[part][f"best_of_{tries}"]["money"] for found in numbers["kinds"].values()]

    parts = numbers["parts"]
    return {
        "of": f"best indicator, middle of {SEARCHES} searches, {first} to "
              f"{parts['searched']['last_day']} (UTC)",
        "kinds": list(KINDS),
        "groups": [
            *([f"{tries:,} {'try' if tries == 1 else 'tries'}", row("searched", tries)]
              for tries in TRIES),
            ["Years after", row("after", INDICATORS)],
        ],
        "note": f"The last row is what the best of {INDICATORS:,} did from "
                f"{parts['after']['first_day']} to {last}",
    }


def tried(sets: int = 180) -> None:
    """The same searches on made-up prices, for a reader who doubts the method."""
    def one(growths: tuple, kind: str, number: int) -> list[float]:
        made = numpy.random.default_rng([99, number]).standard_t(3, (2, HALF)) * 0.035 / 3 ** 0.5
        made += (numpy.log(growths) / HALF - made.mean(axis=1))[:, None]
        found = search(made.ravel(), KINDS[kind], [number + 1, list(KINDS).index(kind)])
        return found["searched"]["money"] > 1

    for name, growths in (("rising", (10, 1.2)), ("flat", (1, 1))):
        for kind in KINDS:
            with ThreadPoolExecutor(AT_ONCE) as pool:
                ahead = list(pool.map(lambda number: one(growths, kind, number), range(sets)))
            print(name, kind, numpy.mean(ahead, axis=0).round(2).tolist())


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
    numbers["parts"]["searched"]["last_day"] = rows[HALF][DAY_FIELD]
    numbers["parts"]["after"]["first_day"] = rows[HALF + 1][DAY_FIELD]
    results = write(
        out or HERE / "results.json",
        # The first row only lends its close to the first change.
        rows=rows[1:],
        numbers=numbers,
        charts={"tries": drawn(numbers, rows[1][DAY_FIELD], rows[-1][DAY_FIELD])},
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
