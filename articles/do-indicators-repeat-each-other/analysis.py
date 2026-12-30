"""Do indicators repeat each other? What is computed.

How alike every two of the twenty indicators are, and how alike each of the 55
older series is to them. The tables in `QUESTION.md`, which was committed before
this file existed, turn that into a result for each. The article's text quotes
nothing that is not in the `results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
"""

from __future__ import annotations

import itertools
import json
import platform
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import pandas
import scipy
import sklearn
import statsmodels
import statsmodels.formula.api
from numpy.lib.stride_tricks import sliding_window_view
from scipy import stats
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "633704af066ea54edbbf883b66e349363d9a9450"
# The prices start here. The chain is read from earlier, because some of its
# older series need two years before their first comparison.
FIRST_DAY = "2017-08-17"
FIRST_CHAIN_DAY = "2016-01-01"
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
    for field in ("open", "high", "low", "close", "volume"):
        positive(price, field)
    amounts = [{DAY_FIELD: day, "amount": amount}
               for day, amount in fetch("daily_amounts.json", DATASET_COMMIT).items()]
    chain = {"amounts": amounts, "bands": table("daily_tx_size.json"),
             "fees": fetch("daily_fees.json", DATASET_COMMIT),
             "coins": fetch("daily_coins.json", DATASET_COMMIT),
             "addresses": table("daily_addresses.json")}
    return {"price": price} | {name: period(rows, FIRST_CHAIN_DAY) for name, rows in chain.items()}


# --- the series --------------------------------------------------------------

TWENTY = (
    "r1", "day_range", "upper_wick_ratio", "lower_wick_ratio", "relative_volume_21",
    "change_30", "change_200", "ER_21", "vol_21", "falls_share_21", "from_high_365",
    "run_length", "switch_rate_49", "amount_7", "transactions_7", "large_share_7",
    "median_fee_rate", "splitting_7", "large_held_change_30", "addresses_change_30",
)

# Data that is drawn as it is, which an older series may be a copy of.
DRAWN = ("volume", "daily_amount", "100-1000 BTC", "1000+ BTC")

# The older series, by what the draft in ROADMAP.md says about them.
OLDER = {
    "replaced": ("relative_volume_20", "ER_20", "vol_20", "switch_rate_50",
                 "ONCHAIN_WHALE_SHARE"),
    "by_formula": ("RVR_20", "RVR_50", "RVR_200", "body_to_range_ratio", "close_in_range",
                   "volume_log1p", "ONCHAIN_AMOUNT_LOG", "ONCHAIN_AMOUNT_TOTAL",
                   "ONCHAIN_TX_WHALE", "ONCHAIN_TX_MID"),
    "nearly": ("ewma_vol", "parkinson_vol", "garman_klass_vol", "atr_pct",
               "TS_20", "TS_50", "TS_200", "LR_20", "LR_50", "LR_200",
               "R_3", "R_7", "R_14", "dist_from_mean_vol_units", "ER_50", "ER_200",
               "run_magnitude_up", "run_magnitude_down", "ONCHAIN_DOMINANCE",
               "ONCHAIN_TX_SMALL"),
    "part_of_another": ("run_length_up", "run_length_down", "upside_semi_vol",
                        "downside_semi_vol"),
    "misleading": ("candle_body", "candle_range", "true_range", "atr", "ONCHAIN_AMOUNT_PCT",
                   "ONCHAIN_WHALE_TX_PCT", "ONCHAIN_DOM_PCT"),
    "compared_already": ("volume_z", "ONCHAIN_VOL_Z", "ONCHAIN_DOM_Z", "ONCHAIN_WHALE_SHARE_Z"),
    "no_question": ("return_accel", "band_w", "band_pos", "time_since_local_high",
                    "time_since_local_low"),
}


# What the draft expected to repeat another.
DRAFTED_TO_REPEAT = ("replaced", "by_formula", "nearly")


def over(values: numpy.ndarray, days: int, measure) -> numpy.ndarray:
    """A measure of the last so many days, on every day that has them."""
    out = numpy.full(len(values), numpy.nan)
    out[days - 1:] = measure(sliding_window_view(values, days))
    return out


def before(values: numpy.ndarray, days: int = 1) -> numpy.ndarray:
    """The value of so many days earlier."""
    return numpy.concatenate([numpy.full(days, numpy.nan), values[:-days]])


def mean(values, days):
    return over(values, days, lambda w: w.mean(axis=1))


def total(values, days):
    return over(values, days, lambda w: w.sum(axis=1))


def highest(values, days):
    return over(values, days, lambda w: w.max(axis=1))


def lowest(values, days):
    return over(values, days, lambda w: w.min(axis=1))


def spread(values, days, ddof=0):
    return over(values, days, lambda w: w.std(axis=1, ddof=ddof))


def slope(values, days):
    """The slope of the straight line through the last days."""
    x = numpy.arange(days) - (days - 1) / 2
    return over(values, days, lambda w: (w - w.mean(axis=1, keepdims=True)) @ x / (x @ x))


def runs(change: numpy.ndarray) -> dict[str, numpy.ndarray]:
    """How long the price has gone one way, and how far, up and down apart."""
    up, down, up_size, down_size = 0, 0, 0.0, 0.0
    out = []
    for value in numpy.nan_to_num(change):
        up, up_size = (up + 1, up_size + value) if value > 0 else (0, 0.0)
        down, down_size = (down + 1, down_size - value) if value < 0 else (0, 0.0)
        out.append((up, down, up_size, down_size))
    names = ("run_length_up", "run_length_down", "run_magnitude_up", "run_magnitude_down")
    return dict(zip(names, numpy.asarray(out, dtype=float).T))


def turned(change: numpy.ndarray) -> numpy.ndarray:
    """1 for a day that went the other way than the day before, 0 for one that
    did not. A day with no change keeps the direction before it."""
    direction = pandas.Series(numpy.sign(change)).replace(0, numpy.nan).ffill().to_numpy()
    out = (direction != before(direction)).astype(float)
    out[numpy.isnan(direction) | numpy.isnan(before(direction))] = numpy.nan
    return out


def price_series(rows: list[dict]) -> dict[str, numpy.ndarray]:
    """Everything that is made from the daily prices."""
    opened, high, low, close, volume = (
        numpy.asarray([row[field] for row in rows], dtype=float)
        for field in ("open", "high", "low", "close", "volume"))
    level = numpy.log(close)
    change = level - before(level)
    span = high - low
    falls, rises = numpy.minimum(change, 0), numpy.maximum(change, 0)
    turns = turned(change)
    run = runs(change)
    true_range = numpy.fmax(span, numpy.fmax(abs(high - before(close)), abs(low - before(close))))
    log_range, log_move = numpy.log(high / low), numpy.log(close / opened)
    top, bottom = highest(high, 100), lowest(low, 100)
    log_volume = numpy.log1p(volume)

    out = {
        "close": close,
        "volume": volume,
        "r1": change,
        "day_range": 100 * (high / low - 1),
        "upper_wick_ratio": (high - numpy.maximum(opened, close)) / span,
        "lower_wick_ratio": (numpy.minimum(opened, close) - low) / span,
        "relative_volume_21": volume / mean(volume, 21),
        "change_30": 100 * (close / before(close, 30) - 1),
        "change_200": 100 * (close / before(close, 200) - 1),
        "vol_21": spread(change, 21),
        "falls_share_21": total(falls ** 2, 21) / total(change ** 2, 21),
        "from_high_365": 100 * (close / highest(high, 365) - 1),
        "run_length": run["run_length_up"] - run["run_length_down"],
        "switch_rate_49": mean(turns, 49),

        "relative_volume_20": volume / mean(volume, 20),
        "vol_20": spread(change, 20),
        "switch_rate_50": mean(turns, 50),
        "body_to_range_ratio": (close - opened) / span,
        "close_in_range": (close - low) / span,
        "volume_log1p": log_volume,
        "volume_z": (log_volume - mean(log_volume, 730)) / spread(log_volume, 730),
        "ewma_vol": numpy.sqrt(pandas.Series(change ** 2).ewm(
            span=20, adjust=False, min_periods=20).mean().to_numpy()),
        "parkinson_vol": numpy.sqrt(mean(log_range ** 2, 20) / (4 * numpy.log(2))),
        "garman_klass_vol": numpy.sqrt(mean(
            log_range ** 2 / 2 - (2 * numpy.log(2) - 1) * log_move ** 2, 20)),
        "atr": mean(true_range, 14),
        "atr_pct": mean(true_range, 14) / close,
        "R_3": level - before(level, 3),
        "R_7": level - before(level, 7),
        "R_14": level - before(level, 14),
        "dist_from_mean_vol_units":
            (level - mean(level, 50)) / (spread(change, 50) * numpy.sqrt(50)),
        "upside_semi_vol": numpy.sqrt(mean(rises ** 2, 20)),
        "downside_semi_vol": numpy.sqrt(mean(falls ** 2, 20)),
        "candle_body": close - opened,
        "candle_range": span,
        "true_range": true_range,
        "return_accel": change - before(change),
        "band_w": (top - bottom) / close,
        "band_pos": (close - bottom) / (top - bottom),
        # Of two equal extremes the earlier one is counted from.
        "time_since_local_high": over(high, 50, lambda w: 49.0 - w.argmax(axis=1)),
        "time_since_local_low": over(low, 50, lambda w: 49.0 - w.argmin(axis=1)),
    } | run
    for days in (20, 21, 50, 200):
        out[f"ER_{days}"] = abs(level - before(level, days)) / total(abs(change), days)
    for days in (20, 50, 200):
        wild = spread(change, days)
        out[f"TS_{days}"] = mean(change, days) / wild
        out[f"LR_{days}"] = slope(level, days) / wild
        out[f"RVR_{days}"] = (level - before(level, days)) / (wild * numpy.sqrt(days))
    return out


def chain_series(data: dict[str, list[dict]]) -> dict[str, numpy.ndarray]:
    """Everything that is made from the chain."""
    def column(name: str, field: str) -> numpy.ndarray:
        return numpy.asarray([row[field] for row in data[name]], dtype=float)

    def columns(name: str, start: str = "") -> numpy.ndarray:
        fields = [f for f in data[name][0] if f != DAY_FIELD and f.startswith(start)]
        return numpy.column_stack([column(name, field) for field in fields])

    def unusual(values: numpy.ndarray) -> numpy.ndarray:
        """How many spreads from the average of the year up to the day."""
        return (values - mean(values, 365)) / spread(values, 365, ddof=1)

    amount = column("amounts", "amount")
    counts = columns("bands")
    large, middle, small = counts[:, -1], counts[:, -2], counts[:, :-2].sum(axis=1)
    every = counts.sum(axis=1)
    dominance = (large + middle) / small
    created, spent = total(column("coins", "created"), 7), total(column("coins", "spent"), 7)
    holding = columns("addresses", "addresses with").sum(axis=1)
    held = columns("addresses", "bitcoin in")
    held_by_largest = 100 * held[:, -1] / held.sum(axis=1)

    return {
        "daily_amount": amount,
        "100-1000 BTC": middle,
        "1000+ BTC": large,
        "amount_7": total(amount, 7),
        "transactions_7": total(every, 7),
        "large_share_7": 100 * total(large, 7) / total(every, 7),
        "median_fee_rate": column("fees", "median_rate"),
        "splitting_7": 100 * (created - spent) / (created + spent),
        "large_held_change_30": held_by_largest - before(held_by_largest, 30),
        "addresses_change_30": 100 * (holding / before(holding, 30) - 1),

        "ONCHAIN_AMOUNT_TOTAL": amount,
        "ONCHAIN_AMOUNT_LOG": numpy.log(amount),
        "ONCHAIN_TX_WHALE": large,
        "ONCHAIN_TX_MID": middle,
        "ONCHAIN_TX_SMALL": small,
        "ONCHAIN_WHALE_SHARE": large / every,
        "ONCHAIN_DOMINANCE": dominance,
        "ONCHAIN_VOL_Z": unusual(numpy.log(amount)),
        "ONCHAIN_DOM_Z": unusual(numpy.log(dominance)),
        "ONCHAIN_WHALE_SHARE_Z": unusual(large / every),
        "ONCHAIN_AMOUNT_PCT": amount / before(amount) - 1,
        "ONCHAIN_WHALE_TX_PCT": large / before(large) - 1,
        "ONCHAIN_DOM_PCT": dominance / before(dominance) - 1,
    }


def all_series(data: dict[str, list[dict]]) -> pandas.DataFrame:
    """Every series on one line of days, with gaps before each begins."""
    chain = pandas.DataFrame(
        chain_series(data), index=[row[DAY_FIELD] for row in data["amounts"]])
    prices = pandas.DataFrame(
        price_series(data["price"]), index=[row[DAY_FIELD] for row in data["price"]])
    return chain.join(prices)


# --- analysis ----------------------------------------------------------------

YEAR = 365
FIRST_JUDGED = "2019-08-16"
# The one series that begins later, and the first day it can be compared.
LATER = {"volume_z": "2020-08-15"}
SAME, CLOSE = 0.9, 0.7
MADE = 0.81
BY_WEEKDAY = ("ONCHAIN_AMOUNT_PCT", "ONCHAIN_WHALE_TX_PCT", "ONCHAIN_DOM_PCT")


def shares(values: pandas.Series, first: str) -> numpy.ndarray:
    """On what share of the year before each day the value was lower, in percent."""
    start, held = values.index.get_loc(first), values.to_numpy()
    if start < YEAR or numpy.isnan(held[start - YEAR:]).any():
        raise DataProblem(f"{values.name} has no whole year before {first}")
    return numpy.asarray([
        stats.percentileofscore(held[day - YEAR:day], held[day], kind="mean")
        for day in range(start, len(held))])


def halves(days: int) -> tuple[slice, slice]:
    """The first half of the days and the last, which has the odd one."""
    return slice(0, days // 2), slice(days // 2, None)


def alike(one: numpy.ndarray, other: numpy.ndarray) -> dict:
    """How alike two series are, on all the days and in each half."""
    first, second = (
        float(numpy.corrcoef(one[half], other[half])[0, 1]) for half in halves(len(one)))
    whole = float(numpy.corrcoef(one, other)[0, 1])
    return {"all": whole, "first_half": first, "second_half": second,
            "lowest": min(abs(whole), abs(first), abs(second))}


def called(lowest_of_three: float) -> str:
    """The name that the first table of QUESTION.md gives."""
    if lowest_of_three >= SAME:
        return "the same story"
    return "close" if lowest_of_three >= CLOSE else "different"


def made_from(target: numpy.ndarray, others: numpy.ndarray) -> float:
    """How well the others give it, by a formula found in one half of the days
    and tried in the other. The lower score of the two ways round."""
    first, second = halves(len(target))
    return min(
        float(r2_score(target[tried],
                       LinearRegression().fit(others[found], target[found]).predict(others[tried])))
        for found, tried in ((first, second), (second, first)))


def result_of_older(lowest_of_three: float, score: float) -> dict:
    """The first line of the third table of QUESTION.md that fits."""
    if lowest_of_three >= SAME:
        return {"line": 1, "name": "repeats one"}
    if score >= MADE:
        return {"line": 2, "name": "repeats several together"}
    if lowest_of_three >= CLOSE:
        return {"line": 3, "name": "close to one"}
    return {"line": 4, "name": "something else"}


def answer(pairs: list[str], scores: list[float]) -> str:
    """The first line of the second table of QUESTION.md that fits."""
    if "the same story" in pairs or max(scores) >= MADE:
        return "yes"
    return "no, but some are close" if "close" in pairs else "no"


def repeats(older: dict, limit: float) -> int:
    """How many older series repeat, if this were the limit. The other limit is
    its square, as it is in QUESTION.md."""
    return sum(one["alike"]["lowest"] >= limit or one["from_the_twenty"] >= limit ** 2
               for one in older.values())


def after_the_review(values: pandas.DataFrame, share: dict, older: dict) -> dict:
    """Added when the result was known, and deciding nothing."""
    level = numpy.log(values["close"])
    same_days = shares((level - level.shift(21)).rename("change_21"), FIRST_JUDGED)
    kept = [name for name, one in older.items() if one["result"]["line"] > 2]
    own = {name: shares(values[name], FIRST_JUDGED) for name in kept}
    same = [(one, other) for one, other in itertools.combinations(kept, 2)
            if alike(own[one], own[other])["lowest"] >= SAME]
    drafted = [one for one in older.values() if one["draft"] in DRAFTED_TO_REPEAT]
    return {
        # The falls' share looks back 21 days, and the change it is close to 30.
        "falls_and_change_over_21_days": alike(share["falls_share_21"], same_days),
        "parkinson_and_garman_klass": alike(
            shares(values["parkinson_vol"], FIRST_JUDGED), own["garman_klass_vol"]),
        "drafted_to_repeat": len(drafted),
        "drafted_and_did_not": sum(one["result"]["line"] > 2 for one in drafted),
        "repeats_at": {f"limit_{round(100 * limit)}": repeats(older, limit)
                       for limit in (0.85, 0.88, 0.92, 0.95)},
        # Among the older ones that repeat nothing they were compared with.
        "older_not_repeating": len(kept),
        "older_the_same_as_each_other": [f"{one} and {other}" for one, other in same],
        "older_with_a_double": len({name for pair in same for name in pair}),
    }


def ranks_alike(values: pandas.DataFrame, one: str, other: str, first: str) -> float:
    """The same comparison without the past year: the values as they are."""
    held = values.loc[first:]
    return float(stats.spearmanr(held[one], held[other]).statistic)


def day_of_the_week(share: numpy.ndarray, days: list[str]) -> float:
    """What part of the movement of a series is only the day of the week."""
    frame = pandas.DataFrame(
        {"share": share, "weekday": [date.fromisoformat(day).weekday() for day in days]})
    return float(statsmodels.formula.api.ols("share ~ C(weekday)", frame).fit().rsquared)


def measure(values: pandas.DataFrame) -> dict:
    """Every figure the article may quote."""
    days = list(values.loc[FIRST_JUDGED:].index)
    share = {name: shares(values[name], FIRST_JUDGED) for name in (*TWENTY, *DRAWN)}
    of_twenty = numpy.column_stack([share[name] for name in TWENTY])

    pairs = {(one, other): alike(share[one], share[other])
             for one, other in itertools.combinations(TWENTY, 2)}
    names = [called(pair["lowest"]) for pair in pairs.values()]
    twenty = {}
    for place, name in enumerate(TWENTY):
        nearest = max((pair for pair in pairs if name in pair), key=lambda p: pairs[p]["lowest"])
        twenty[name] = {
            "nearest": nearest[nearest[0] == name],
            "alike": pairs[nearest]["lowest"],
            "from_the_others": made_from(share[name], numpy.delete(of_twenty, place, axis=1)),
        }

    older = {}
    for draft, series in OLDER.items():
        for name in series:
            first = LATER.get(name, FIRST_JUDGED)
            own, late = shares(values[name], first), days.index(first)
            compared = {other: alike(own, share[other][late:]) for other in (*TWENTY, *DRAWN)}
            nearest = max(compared, key=lambda other: compared[other]["lowest"])
            score = made_from(own, of_twenty[late:])
            older[name] = {
                "draft": draft, "nearest": nearest, "alike": compared[nearest],
                "values_alike": ranks_alike(values, name, nearest, first),
                "from_the_twenty": score,
                "result": result_of_older(compared[nearest]["lowest"], score),
            }

    counted = [one["result"]["name"] for one in older.values()]
    first, second = halves(len(days))
    return {
        "judged": {"days": len(days), "first": days[0], "last": days[-1],
                   "second_half_from": days[second.start]},
        "limits": {"same": SAME, "close": CLOSE, "made": MADE},
        "twenty": {
            "count": len(TWENTY),
            "pairs": len(pairs),
            "same": names.count("the same story"),
            "close": names.count("close"),
            "different": names.count("different"),
            "can_be_made": sum(one["from_the_others"] >= MADE for one in twenty.values()),
            "answer": answer(names, [one["from_the_others"] for one in twenty.values()]),
            "each": twenty,
            # Every pair that is not simply different, the most alike first.
            "alike": [
                {"one": one, "other": other, "called": called(pair["lowest"]),
                 "values_alike": ranks_alike(values, one, other, FIRST_JUDGED), **pair}
                for (one, other), pair in sorted(
                    pairs.items(), key=lambda item: -item[1]["lowest"])
                if called(pair["lowest"]) != "different"],
            "lowest_of_each_pair": {
                f"{one} and {other}": pair["lowest"] for (one, other), pair in pairs.items()},
        },
        "older": {
            "count": len(older),
            "repeats_one": counted.count("repeats one"),
            "repeats_several": counted.count("repeats several together"),
            "close": counted.count("close to one"),
            "something_else": counted.count("something else"),
            "each": older,
        },
        "day_of_the_week": {
            name: day_of_the_week(shares(values[name], FIRST_JUDGED), days)
            for name in BY_WEEKDAY},
        "after_the_review": after_the_review(values, share, older),
    }


def by_likeness(numbers: dict) -> dict:
    """How many pairs of the twenty are how alike, as the article's figure draws them."""
    judged, twenty = numbers["judged"], numbers["twenty"]
    # In tenths, so that the two limits are edges.
    edges = [tenth / 10 for tenth in range(11)]
    counts, _ = numpy.histogram(list(twenty["lowest_of_each_pair"].values()), bins=edges)
    return {
        "of": f"{twenty['pairs']} pairs of {twenty['count']} indicators, "
              f"{judged['first']} to {judged['last']} (UTC)",
        "edges": edges,
        "counts": [int(count) for count in counts],
        "close": CLOSE,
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
    data = published()
    numbers = measure(all_series(data))
    results = write(
        out or HERE / "results.json",
        rows=data["price"],
        numbers=numbers,
        charts={"pairs": by_likeness(numbers)},
        libraries={
            "numpy": numpy.__version__,
            "pandas": pandas.__version__,
            "scikit-learn": sklearn.__version__,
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
