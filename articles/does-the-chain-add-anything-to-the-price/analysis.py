"""Does the chain add anything to a prediction made from the price alone?

Two predictions of the same day, one that knows the price's past and one that
also knows seven measures of the chain, each learned only from the days before.
The table in `QUESTION.md`, which was committed before this file existed, turns
the difference between their errors into an answer. The article's text quotes
nothing that is not in the `results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
    python analysis.py tried    # the rules on made-up histories, printed
"""

from __future__ import annotations

import json
import platform
import re
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy
import scipy
from numpy.lib.stride_tricks import sliding_window_view
from scipy import stats
from scipy.signal import lfilter

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "6a3ed7e065be6a20989f310e51f31bf4a880fc28"
FIRST_DAY = "2017-08-17"
# Two of the measures are changes, and need the day before.
FIRST_CHAIN_DAY = "2017-08-16"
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


def period(rows: list[dict], first_day: str) -> list[dict]:
    """The rows from a first day to LAST_DAY, with no day missing."""
    kept = [row for row in until(rows, LAST_DAY) if row[DAY_FIELD] >= first_day]
    if kept[0][DAY_FIELD] != first_day:
        raise DataProblem(f"{first_day} is not in the data")
    consecutive(kept)
    return kept


def table(name: str, commit: str = DATASET_COMMIT) -> list[dict]:
    """A dataset published as a header and lines, as one row per day."""
    header, *lines = fetch(name, commit)
    if header[0] != DAY_FIELD:
        raise DataProblem(f"the first column of {name} is {header[0]!r}")
    return [dict(zip(header, line, strict=True)) for line in lines]


def published() -> dict[str, list[dict]]:
    """The six datasets, one row per day in each."""
    price = period([{DAY_FIELD: row["timestamp"], **row}
                    for row in fetch("daily_price.json", DATASET_COMMIT)], FIRST_DAY)
    for field in ("high", "low", "close", "volume"):
        positive(price, field)
    amounts = [{DAY_FIELD: day, "amount": amount}
               for day, amount in fetch("daily_amounts.json", DATASET_COMMIT).items()]
    chain = {"amounts": amounts, "bands": table("daily_tx_size.json"),
             "fees": fetch("daily_fees.json", DATASET_COMMIT),
             "coins": fetch("daily_coins.json", DATASET_COMMIT),
             "addresses": table("daily_addresses.json")}
    chain = {name: period(rows, FIRST_CHAIN_DAY) for name, rows in chain.items()}
    for name, field in (("amounts", "amount"), ("fees", "median_rate"),
                        ("coins", "created"), ("coins", "spent")):
        positive(chain[name], field)
    return {"price": price} | chain


# --- the measures of a day (the seven are copied from
# articles/does-the-price-move-first-or-the-chain) ---------------------------------------------------

PRICE = ("how_far", "which_way")
CHAIN = ("bitcoin_moved", "transactions", "very_large", "fee_rate", "splitting",
         "largest_holders", "addresses")


def measures(data: dict[str, list[dict]]) -> dict[str, numpy.ndarray]:
    """One value for each day, from FIRST_DAY: the two, the seven, and the trade
    on the market."""
    def column(name: str, field: str) -> numpy.ndarray:
        return numpy.asarray([row[field] for row in data[name]], dtype=float)

    def columns(name: str, start: str = "") -> numpy.ndarray:
        fields = [f for f in data[name][0] if f != DAY_FIELD and f.startswith(start)]
        return numpy.column_stack([column(name, field) for field in fields])

    log = numpy.log
    counts = columns("bands")
    held = columns("addresses", "bitcoin in")
    share = held[:, -1] / held.sum(axis=1)
    holding = log(columns("addresses", "addresses with").sum(axis=1))
    change = numpy.diff(log(column("price", "close")))
    # The chain has one day more in front, which the two changes use up.
    return {
        "how_far": log(log(column("price", "high") / column("price", "low"))),
        "which_way": numpy.concatenate([[numpy.nan], change]),
        "bitcoin_moved": log(column("amounts", "amount"))[1:],
        "transactions": log(counts.sum(axis=1))[1:],
        "very_large": log(counts[:, -1] / counts.sum(axis=1))[1:],
        "fee_rate": log(column("fees", "median_rate"))[1:],
        "splitting": log(column("coins", "created") / column("coins", "spent"))[1:],
        "largest_holders": numpy.diff(share),
        "addresses": numpy.diff(holding),
        "traded": log(column("price", "volume")),
    }


# --- analysis ----------------------------------------------------------------

USUAL = 28
# The price's own past, as averages of so many days.
PASTS = (1, 7, 28)
PERIOD = 28
# The first day that is learned from, and the first that is judged.
LEARNED_FROM = "2017-09-22"
JUDGED_FROM = "2019-09-18"
# 5% shared by the two answers.
LEVEL = 0.05 / len(PRICE)
# From here a gain is large enough to matter.
SIZE = 0.01
WEEK = 7


def before(values: numpy.ndarray, days: int) -> numpy.ndarray:
    """For each day, the average of the days before it. The day is not in it."""
    out = numpy.full(len(values), numpy.nan)
    out[days:] = sliding_window_view(values, days)[:-1].mean(axis=1)
    return out


def day_before(values: numpy.ndarray) -> numpy.ndarray:
    """For each day, the day before it less the average of the 28 before that one."""
    return before(values - before(values, USUAL), 1)


def price_knows(far: numpy.ndarray, way: numpy.ndarray, weekday: numpy.ndarray) -> numpy.ndarray:
    """What the price alone says about each day before it begins."""
    return numpy.column_stack(
        [numpy.ones(len(far))] + [weekday == day for day in range(1, 7)]
        + [before(one, days) for one in (far, way) for days in PASTS]).astype(float)


def errors(known: numpy.ndarray, happened: numpy.ndarray, learn: int, judge: int,
           ahead: int = 1) -> numpy.ndarray:
    """The average error in each period, learned again before each of them.

    `happened` may be about several days, the last of them `ahead` - 1 days
    later. Only what was over when the period began is learned from.
    """
    out = []
    for start in range(judge, len(happened), PERIOD):
        past = slice(learn, start - ahead + 1)
        fitted = numpy.linalg.lstsq(known[past], happened[past], rcond=None)[0]
        period = slice(start, start + PERIOD)
        # Nothing is judged whose days are not over when the data ends.
        out.append(numpy.nanmean((happened[period] - known[period] @ fitted) ** 2))
    return numpy.asarray(out)


def gain(less: numpy.ndarray, more: numpy.ndarray) -> dict:
    """By what part the errors of the second are smaller than those of the first."""
    saved, whole = less - more, less.mean()
    ends = stats.ttest_1samp(saved, 0).confidence_interval(1 - LEVEL)
    middle = len(saved) // 2
    return {"gain": float(saved.mean() / whole),
            "low": float(ends.low / whole), "high": float(ends.high / whole),
            "first_half": float(saved[:middle].mean() / less[:middle].mean()),
            "second_half": float(saved[middle:].mean() / less[middle:].mean())}


def answer(found: dict) -> str:
    """The first line of the table in QUESTION.md that fits."""
    if found["low"] > 0:
        both = found["first_half"] > 0 and found["second_half"] > 0
        return "yes" if found["gain"] >= SIZE and both else "a little"
    return "no" if found["high"] < SIZE else "not clear"


def compared(values: dict[str, numpy.ndarray], weekday: numpy.ndarray,
             learn: int, judge: int) -> dict:
    """The main figure for how far and for which way, and what stands beside it."""
    alone = price_knows(values["how_far"], values["which_way"], weekday)
    chain = {name: day_before(values[name]) for name in CHAIN}
    both = numpy.column_stack([alone, *chain.values()])
    out = {}
    for price in PRICE:
        happened = values[price]
        less = errors(alone, happened, learn, judge)
        main = gain(less, errors(both, happened, learn, judge))
        out[price] = main | {"answer": answer(main)}
        if "traded" not in values:
            continue

        traded = numpy.column_stack([alone, day_before(values["traded"])])
        ahead = numpy.full(len(happened), numpy.nan)
        ahead[:len(happened) - WEEK + 1] = sliding_window_view(happened, WEEK).mean(axis=1)
        out[price] |= {
            "each": {name: gain(less, errors(numpy.column_stack([alone, one]),
                                             happened, learn, judge))
                     for name, one in chain.items()},
            "knowing_trade": gain(
                errors(traded, happened, learn, judge),
                errors(numpy.column_stack([traded, *chain.values()]), happened, learn, judge)),
            "trade_alone": gain(less, errors(traded, happened, learn, judge)),
            "next_seven_days": gain(errors(alone, ahead, learn, judge, WEEK),
                                    errors(both, ahead, learn, judge, WEEK)),
            "price_only": gain(errors(alone[:, :1], happened, learn, judge), less),
        }
    return out


def rounded(held):
    """The same figures to nine decimals. The last digits depend on how many
    threads the machine adds them up in, and the file must not."""
    if isinstance(held, dict):
        return {name: rounded(one) for name, one in held.items()}
    return round(held, 9) if isinstance(held, float) else held


def measure(rows: list[dict], values: dict[str, numpy.ndarray]) -> dict:
    """Every figure the article may quote."""
    days = [row[DAY_FIELD] for row in rows]
    weekday = numpy.asarray([date.fromisoformat(day).weekday() for day in days])
    learn, judge = days.index(LEARNED_FROM), days.index(JUDGED_FROM)
    judged = len(days) - judge
    if judged % PERIOD:
        raise DataProblem(f"{judged} days are not whole periods of {PERIOD}")
    periods = judged // PERIOD
    return {
        "judged": {"days": judged, "periods": periods, "first": days[judge], "last": days[-1],
                   "second_half_from": days[judge + periods // 2 * PERIOD],
                   "learned_from": days[learn]},
        "size": SIZE, "level": LEVEL,
        **rounded(compared(values, weekday, learn, judge)),
    }


NAMES = {"bitcoin_moved": "Bitcoin moved", "transactions": "Transactions",
         "very_large": "Very large ones", "fee_rate": "Fee rate", "splitting": "Splitting",
         "largest_holders": "Largest holders", "addresses": "Addresses"}


def gains(numbers: dict) -> dict:
    """Each gain with its range, as the article's figures draw them: all seven
    together, each alone, and the trade on the market."""
    judged = numbers["judged"]

    def rows(found: dict) -> list:
        named = [("All seven", found), *((NAMES[name], found["each"][name]) for name in CHAIN),
                 ("Market trading", found["trade_alone"])]
        return [[name, [one["low"], one["gain"], one["high"]]] for name, one in named]

    return {
        "of": f"{judged['days']} days, {judged['first']} to {judged['last']} (UTC)",
        "size": SIZE,
        "groups": {price: rows(numbers[price]) for price in PRICE},
    }


# --- the rules on made-up histories ------------------------------------------

KINDS = [("nothing", 0), ("explains", 0.01), ("explains", 0.02), ("explains", 0.03),
         ("explains", 0.05), ("same day", 0.3), ("hidden", 0.3), ("hidden", 0.6)]


def made_up(kind: str, part: float, seed: int, days: int = 3422) -> tuple[str, ...]:
    """The two answers on one made-up history, as long as the real one."""
    random = numpy.random.default_rng([144, seed])

    def slow(half: float, many: int = 1) -> numpy.ndarray:
        """Series that forget one half in so many days."""
        keeps = 0.5 ** (1 / half)
        noise = random.standard_normal((many, days + 1000))
        return lfilter([1], [1, -keeps], noise, axis=1)[:, 1000:] * (1 - keeps ** 2) ** 0.5

    weekday = numpy.arange(days) % 7
    quiet = -0.5 * (weekday >= 5)
    wild, hidden = slow(30)[0], slow(10)[0]
    chain = 0.6 * slow(3, 7) + 0.8 * random.standard_normal((7, days)) + quiet
    far = 0.5 * wild + 0.75 * random.standard_normal(days) + quiet
    way = numpy.exp(0.5 * wild) * random.standard_t(4, days)
    if kind == "explains":
        # Three of the seven say something about the next day.
        says = stats.zscore(numpy.roll((chain[:3] - quiet).sum(axis=0), 1))
        far = far + part ** 0.5 * 0.75 * says
        way = way + part ** 0.5 * way.std() * says
    elif kind == "same day":
        chain[:3] += part * stats.zscore(far)
    elif kind == "hidden":
        far = far + part * hidden
        chain[:3] += part * hidden
    values = {"how_far": far, "which_way": way, **dict(zip(CHAIN, chain, strict=True))}
    found = compared(values, weekday, 36, 762)
    return tuple(found[price]["answer"] for price in PRICE)


def tried(histories: int = 100) -> None:
    """How often each answer comes out on made-up histories, printed."""
    names = ("yes", "a little", "no", "not clear")
    print("of", histories, "histories:", ", ".join(names))
    with ProcessPoolExecutor(4) as pool:
        for kind, part in KINDS:
            found = list(pool.map(made_up, [kind] * histories, [part] * histories,
                                  range(histories), chunksize=5))
            print(kind, part, *(f"{price} {[sum(one[side] == name for one in found) for name in names]}"
                                for side, price in enumerate(PRICE)))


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
    data = published()
    numbers = measure(data["price"], measures(data))
    results = write(
        out or HERE / "results.json",
        rows=data["price"],
        numbers=numbers,
        charts={"gains": gains(numbers)},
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
