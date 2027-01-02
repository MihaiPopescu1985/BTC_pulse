"""When did Bitcoin behave strangely? What is computed.

The strangest moments of the market and of the chain, whether they fall at the
same time, and the ordinary days that a later search for causes will need. The
rules are in `QUESTION.md`, which was committed before this file existed. The
article's text quotes nothing that is not in the `results.json` this writes.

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
import sklearn
from sklearn.covariance import MinCovDet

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


def table(name: str, commit: str = DATASET_COMMIT) -> list[dict]:
    """A dataset published as a header and lines, as one row per day."""
    header, *lines = fetch(name, commit)
    if header[0] != DAY_FIELD:
        raise DataProblem(f"the first column of {name} is {header[0]!r}")
    return [dict(zip(header, line, strict=True)) for line in lines]


# --- the six measures --------------------------------------------------------

MARKET = ("range", "traded")
CHAIN = ("moved", "transactions", "fee_rate", "merged")
MEASURES = MARKET + CHAIN


def measures() -> pandas.DataFrame:
    """The six measures of every day."""
    price = [{DAY_FIELD: row["timestamp"], **row} for row in fetch("daily_price.json", DATASET_COMMIT)]
    amounts = [{DAY_FIELD: day, "amount": amount}
               for day, amount in fetch("daily_amounts.json", DATASET_COMMIT).items()]
    price, amounts, bands, fees, coins = (period(rows, FIRST_DAY) for rows in (
        price, amounts, table("daily_tx_size.json"),
        fetch("daily_fees.json", DATASET_COMMIT), fetch("daily_coins.json", DATASET_COMMIT)))
    for rows, fields in ((price, ("open", "high", "low", "close", "volume")),
                         (amounts, ("amount",)), (fees, ("median_rate",)),
                         (coins, ("created", "spent"))):
        for field in fields:
            positive(rows, field)

    def column(rows, field):
        return numpy.array([row[field] for row in rows], dtype=float)

    transactions = [sum(value for name, value in row.items() if name != DAY_FIELD) for row in bands]
    days = [row[DAY_FIELD] for row in price]
    return pandas.DataFrame({
        "range": numpy.log(column(price, "high") / column(price, "low")),
        "traded": numpy.log(column(price, "volume")),
        "moved": numpy.log(column(amounts, "amount")),
        "transactions": numpy.log(numpy.array(transactions, dtype=float)),
        "fee_rate": numpy.log(column(fees, "median_rate")),
        "merged": numpy.log(column(coins, "spent") / column(coins, "created")),
    }, index=days)


# --- the method, as QUESTION.md sets it --------------------------------------

SIDES = {"market": MARKET, "chain": CHAIN}
WEEKS = 13
SPREAD_DAYS = 91
MOMENTS = 25
APART = 15              # days between the strangest days of two moments, at the least
NEAR = 3                # days between two moments that match, at the most
AT_LEAST = 60           # days the chain's moments are moved by, at the least
SMALL_P = 0.05
TOGETHER = 9            # of the 25
SEED = 20261231
HALVING = "2024-04-20"  # looked at afterwards, and it decides nothing


def unusual(values: pandas.DataFrame) -> pandas.DataFrame:
    """How far each value is from its usual one, in its own usual sizes."""
    usual = pandas.concat(
        [values.iloc[day::7].shift(1).rolling(WEEKS).median() for day in range(7)]
    ).sort_index()
    away = values - usual
    size = away.abs().shift(1).rolling(SPREAD_DAYS).median()
    return (away / size).iloc[WEEKS * 7 + SPREAD_DAYS:]


def strangeness(away: pandas.DataFrame) -> numpy.ndarray:
    """How far each day is from an ordinary one, all the measures together."""
    values = away.to_numpy()
    return numpy.sqrt(MinCovDet(random_state=SEED).fit(values).mahalanobis(values))


def moments(strange: numpy.ndarray, wanted: int = MOMENTS) -> list[int]:
    """The strangest day of each of the strangest moments, the strangest first."""
    taken: list[int] = []
    for day in numpy.argsort(-strange, kind="stable").tolist():
        if all(abs(day - other) >= APART for other in taken):
            taken.append(day)
        if len(taken) == wanted:
            break
    return taken


def matched(market: list[int], chain: list[int], n: int, near: int = NEAR) -> list[bool]:
    """Which moments of the market have one of the chain close by. Time is a ring."""
    away = numpy.abs(numpy.subtract.outer(market, chain))
    return (numpy.minimum(away, n - away).min(axis=1) <= near).tolist()


def together(market: list[int], chain: list[int], n: int, near: int = NEAR) -> dict:
    """How many moments match, and how many do when the chain's are moved in time."""
    found = sum(matched(market, chain, n, near))
    luck = numpy.array([
        sum(matched(market, ((numpy.array(chain) + by) % n).tolist(), n, near))
        for by in range(AT_LEAST, n - AT_LEAST + 1)])
    return {"matched": found, "of": len(market), "luck": float(luck.mean()),
            "luck_most": int(luck.max()), "moves": len(luck),
            "p": float((1 + (luck >= found).sum()) / (1 + len(luck)))}


def answer(found: dict) -> dict:
    """The first line of the table that fits."""
    if found["p"] >= SMALL_P:
        return {"line": 1, "name": "apart"}
    if found["matched"] >= TOGETHER:
        return {"line": 2, "name": "together"}
    return {"line": 3, "name": "sometimes"}


def ordinary(days: list[str], strange: dict, taken: dict) -> list[dict]:
    """One ordinary day for each moment, from its year and on its weekday."""
    random = numpy.random.default_rng(SEED)
    dates = [date.fromisoformat(day) for day in days]
    calm = numpy.all([one <= numpy.median(one) for one in strange.values()], axis=0)
    busy = [day for side in taken.values() for day in side]
    drawn = []
    for moment, side in sorted((day, side) for side, some in taken.items() for day in some):
        fits = [day for day, when in enumerate(dates)
                if calm[day] and when.year == dates[moment].year
                and when.weekday() == dates[moment].weekday()
                and all(abs(day - other) >= APART for other in busy)]
        chosen = int(random.choice(fits)) if fits else None
        if chosen is not None:
            busy.append(chosen)
        drawn.append({"for": days[moment], "side": side, "choices": len(fits),
                      "day": None if chosen is None else days[chosen]})
    return drawn


def told(day: int, away: pandas.DataFrame, strange: numpy.ndarray, match: bool) -> dict:
    """One moment, as the article lists it."""
    row = away.iloc[day]
    furthest = row.abs().idxmax()
    return {"day": away.index[day], "strangeness": float(strange[day]), "furthest": furthest,
            "direction": "more" if row[furthest] > 0 else "less",
            "usual_sizes": float(abs(row[furthest])), "matched": match,
            "measures": {name: float(value) for name, value in row.items()}}


def after_looking(told_moments: dict, chain: numpy.ndarray, days: list[str]) -> dict:
    """What was noticed once the list was there. It decides nothing."""
    kinds: dict[str, int] = {}
    for one in told_moments["chain"]:
        kind = f"{one['direction']}_{one['furthest']}"
        kinds[kind] = kinds.get(kind, 0) + 1
    first, second = (one["strangeness"] for one in told_moments["market"][:2])
    halving = chain[days.index(HALVING)]
    return {
        "chain_kinds": kinds,
        "merging_on_sundays": sum(
            one["furthest"] == "merged" and date.fromisoformat(one["day"]).weekday() == 6
            for one in told_moments["chain"]),
        "market_first_over_second": first / second,
        "halving": {"day": HALVING, "rank": int(1 + (chain > halving).sum())},
    }


def after_the_review(values: pandas.DataFrame, numbers: dict) -> dict:
    """What a reader of the draft asked for. It decides nothing, and the list stays."""
    other = values.assign(range=numpy.log(values["range"]))
    away = unusual(other)[list(MARKET)]
    strange = strangeness(away)
    market = moments(strange)
    chain = [away.index.get_loc(one["day"]) for one in numbers["moments"]["chain"]]
    listing = [told(day, away, strange, False) for day in market]
    before = {one["day"] for one in numbers["moments"]["market"]}
    dates = [date.fromisoformat(day) for day in numbers["search_list"]]
    low = sorted(one["day"] for one in numbers["moments"]["chain"]
                 if (one["furthest"], one["direction"]) == ("fee_rate", "less"))
    return {
        "range_as_a_ratio": {
            **together(market, chain, len(away)),
            "same_days": sum(one["day"] in before for one in listing),
            "traded_stands_out": sum(one["furthest"] == "traded" for one in listing),
        },
        "low_fees": {"first": low[0], "last": low[-1]},
        "without_ordinary": [one["for"] for one in numbers["ordinary"] if one["day"] is None],
        # Ordinary days keep away from all others, so two dates close together are both strange.
        "told_by_dates_alone": sum(
            any(0 < abs((one - two).days) < APART for two in dates) for one in dates),
    }


def timeline(numbers: dict) -> dict:
    """Both lists on one line of time, and which moments match."""
    return {
        "first": numbers["days"]["first"], "last": numbers["days"]["last"], "near": NEAR,
        "sides": {side: sorted([one["day"], one["matched"]] for one in some)
                  for side, some in numbers["moments"].items()},
    }


def measure(values: pandas.DataFrame) -> dict:
    """Every figure of the article."""
    away = unusual(values)
    days, n = list(away.index), len(away)
    strange = {side: strangeness(away[list(names)]) for side, names in SIDES.items()}
    taken = {side: moments(one) for side, one in strange.items()}
    found = together(taken["market"], taken["chain"], n)
    match = {"market": matched(taken["market"], taken["chain"], n),
             "chain": matched(taken["chain"], taken["market"], n)}
    calm_days = ordinary(days, strange, taken)
    listed = {days[day] for side in taken.values() for day in side}
    listed |= {one["day"] for one in calm_days if one["day"]}
    others = {f"within_{near}": together(taken["market"], taken["chain"], n, near)
              for near in (1, 7)}
    for wanted in (15, 40):
        more = {side: moments(one, wanted) for side, one in strange.items()}
        others[f"moments_{wanted}"] = together(more["market"], more["chain"], n)
    listing = {side: [told(day, away[list(SIDES[side])], strange[side], one)
                      for day, one in zip(taken[side], match[side], strict=True)] for side in SIDES}
    return {
        "days": {"n": n, "first": days[0], "last": days[-1]},
        "moments": listing,
        "after_looking": after_looking(listing, strange["chain"], days),
        "years": {side: {str(year): sum(days[day].startswith(str(year)) for day in taken[side])
                         for year in range(int(days[0][:4]), int(days[-1][:4]) + 1)}
                  for side in SIDES},
        "found": {**found, "answer": answer(found)},
        "other_choices": others,
        "ordinary": calm_days,
        "ordinary_found": sum(one["day"] is not None for one in calm_days),
        "search_list": sorted(listed),
        "limits": {"weeks": WEEKS, "spread_days": SPREAD_DAYS, "moments": MOMENTS,
                   "apart": APART, "near": NEAR, "together": TOGETHER},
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
    numbers["after_the_review"] = after_the_review(values, numbers)
    results = write(
        out or HERE / "results.json",
        rows=[{DAY_FIELD: day} for day in values.index],
        numbers=numbers,
        charts={"moments": timeline(numbers)},
        libraries={
            "numpy": numpy.__version__,
            "pandas": pandas.__version__,
            "scikit-learn": sklearn.__version__,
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
