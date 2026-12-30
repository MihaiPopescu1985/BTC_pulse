"""Write the catalogue of the published datasets, and a schema for each.

A dataset is a column of numbers until something says what the numbers mean.
Until now that something was a docstring in this package, which a reader
holding only the JSON file could not see: spike 10.1 watched six agents work
out the definitions by reading `datagen/src/*.py`, and every one of them had to
stop and decide whether a low day was a truncated day before trusting anything.
The catalogue is those definitions, published beside the data they describe.

**Nothing countable here is typed.** Coverage and every figure in a notable
day's note is read out of the datasets when this runs, because a count written
into prose is wrong by the next sync -- which is exactly how `README.md` came
to claim 6547 days for a week after there were 6555.

What is typed is what the data cannot say about itself: what a column means,
which script wrote it, how it is checked, and the handful of definitions that
surprise people. Those live here because this package writes the datasets, and
a description kept anywhere else would be free to drift from them.

The schemas are written from the same descriptions, so a field that gains a
unit here gains a check there, rather than the two agreeing only on the day
somebody remembers to change both.
"""
from __future__ import annotations

import json
import statistics
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from datagen import (
    daily_addresses,
    daily_amounts,
    daily_coins,
    daily_fees,
    daily_price,
    daily_range_forecast,
    daily_range_forecast_2,
    daily_tx_size,
)
from datagen.coins_database import DayCoins
from datagen.fixed_rules import USUAL_DAYS, Forecast
from datagen.paths import DATASETS_DIR
from datagen.validation import write_json_file

DEFAULT_PATH = str(DATASETS_DIR / "catalog.json")
SCHEMA_DIR = DATASETS_DIR / "schema"

#: How `generated` is spelled, read and written by the one format, so that a
#: stamp this package wrote is a stamp it can carry forward.
STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

REPOSITORY = "MihaiPopescu1985/BTC_pulse"
LIVE_BASE = "https://mihaipopescu1985.github.io/BTC_pulse/datasets"
PINNED_TEMPLATE = (
    f"https://cdn.jsdelivr.net/gh/{REPOSITORY}@{{commit}}/datasets/{{file}}"
)

CC0 = "CC0-1.0"
NOT_OURS = "NOASSERTION"

#: Where a dated snapshot of the whole repository is archived, as the DOI that
#: always resolves to the most recent one. Zenodo mints a second DOI for each
#: release; this file states the first on purpose, for the reason the citation
#: file gives for recording no commit -- a version named here would be stale at
#: the next release, and this one never is.
ARCHIVE_DOI = "10.5281/zenodo.25541212"
ARCHIVE_URL = f"https://doi.org/{ARCHIVE_DOI}"

#: Where copies of the datasets this project may license are also served. The
#: config names are the file stems, which is what the export beside them
#: builds the tables as.
MIRROR_BASE = "https://huggingface.co/datasets/mihaineken/btc-pulse"
MIRROR_HOST = "Hugging Face"

#: The files that are really there. A person uploads the copy, so a dataset is
#: added here once it can be fetched from that host, and not when it is
#: published here: the address of a copy nobody made is a dead link.
MIRRORED = frozenset({
    daily_amounts.DAILY_AMOUNTS_JSON.name,
    daily_tx_size.DAILY_TX_SIZE_JSON.name,
})

#: What each dataset is about, in the words somebody would search for.
#:
#: Editorial rather than measured, and the only thing in this file that is:
#: every other string here describes something the data does, and these
#: describe what a reader might call it. Per-dataset rather than a shared list
#: with additions, because a shared list would have to say something true of
#: all of them -- and "on-chain data" is false of the price, which is not on the
#: chain, while "open data" is false of it too, since it is the one file here
#: that nobody may relicense.
AMOUNTS_KEYWORDS = (
    "bitcoin", "blockchain", "on-chain data", "transaction outputs",
    "daily totals", "UTC days", "time series", "open data",
)
TX_SIZE_KEYWORDS = (
    "bitcoin", "blockchain", "on-chain data", "transaction counts",
    "value bands", "daily totals", "UTC days", "time series", "open data",
)
FEES_KEYWORDS = (
    "bitcoin", "blockchain", "on-chain data", "transaction fees", "fee rate",
    "sat/vB", "daily totals", "UTC days", "time series", "open data",
)
COINS_KEYWORDS = (
    "bitcoin", "blockchain", "on-chain data", "UTXO", "unspent outputs",
    "outputs created", "outputs spent", "daily totals", "UTC days",
    "time series", "open data",
)
ADDRESSES_KEYWORDS = (
    "bitcoin", "blockchain", "on-chain data", "addresses", "address balances",
    "bitcoin distribution", "value bands", "UTC days", "time series", "open data",
)
PRICE_KEYWORDS = (
    "bitcoin", "price", "BTCUSDT", "OHLC candles", "daily candles",
    "Binance", "UTC days", "time series",
)
RANGE_FORECAST_KEYWORDS = (
    "bitcoin", "forecast", "probability", "volatility", "daily range",
    "BTCUSDT", "Binance", "UTC days", "time series",
)

#: The one wording for the price series, which is not ours to license. It is
#: repeated verbatim in LICENSE, LICENSE-DATA, README.md, CITATION.cff and the
#: site's front door, and a test holds this copy to those.
PRICE_TERMS = (
    "Source: Binance (BTCUSDT, public API). Not covered by BTC_pulse's "
    "licenses; no rights are granted by BTC_pulse; use is subject to Binance's "
    "terms."
)

#: The same for what is worked out from it, where the work is ours and the prices
#: under it are not.
FROM_PRICE_TERMS = f"Worked out by BTC_pulse from daily_price.json. {PRICE_TERMS}"

ABOUT = (
    "Bitcoin's daily history, parsed from a full node's own block files. These "
    "files hold raw daily values and nothing derived: no moving average, no "
    "volatility, no z-score. A derived series is defined where it is computed "
    "-- in the viewer for what the charts draw, and in an article's analysis.py "
    "for what that article claims -- because the window and the convention are "
    "part of the figure and travel with it. "
    "The two range forecasts are the one exception: each holds what a fixed rule "
    "said about each day, written down when it said it, and a forecast that is "
    "worked out afterwards proves nothing."
)

#: The days the block subsidy halved, by the block that did it. They are here
#: because a reader who knows the date goes looking for it, and a day somebody
#: looks for is a day the catalogue should already have an answer about.
HALVINGS = {
    "2012-11-28": "block 210,000, the first halving",
    "2016-07-09": "block 420,000, the second halving",
    "2020-05-11": "block 630,000, the third halving",
    "2024-04-20": "block 840,000, the fourth halving",
}

#: How many of a dataset's own extreme days to name.
EXTREMES = 3

#: The trailing window a day is compared with, in days.
WINDOW = 28

HOW_CHOSEN = (
    "Two rules, both reproducible, applied to each dataset and then merged in "
    "date order. First, every day on which the block subsidy halved that falls "
    "inside the dataset's coverage: a reader who knows the date goes looking "
    "for it. Second, the "
    f"{EXTREMES} days whose value sits furthest from the median of the "
    f"{WINDOW} days before it, measured as the size of the log ratio, counting "
    "only days whose trailing median is at least the dataset's own all-time "
    "median -- which leaves out the years when the chain was small enough that "
    "any day could double it. The final day is never considered, because it "
    "may still be in progress. The forecasts have none, because a chance "
    "has no usual level. No cause is attributed to any day: the notes "
    "say what the data shows and stop there."
)


def _coverage(days: list[str]) -> dict[str, Any]:
    """First day, last day and how many -- read, never typed."""
    return {
        "first_day": days[0] if days else None,
        "last_day": days[-1] if days else None,
        "days": len(days),
    }


def _extreme_days(days: list[str], values: list[float]) -> list[str]:
    """The days furthest from their own trailing median, busiest era only.

    The last day is excluded: it is the one that may be half a day, and a rule
    that can nominate it would nominate a different "extreme" every morning.
    """
    if len(days) <= WINDOW + 1:
        return []
    overall = statistics.median(values)
    scored: list[tuple[float, str]] = []
    for index in range(WINDOW, len(days) - 1):
        window = values[index - WINDOW:index]
        base = statistics.median(window)
        value = values[index]
        if base < overall or base <= 0 or value <= 0:
            continue
        ratio = value / base
        scored.append((abs(_log(ratio)), days[index]))
    scored.sort(reverse=True)
    return [day for _, day in scored[:EXTREMES]]


def _log(value: float) -> float:
    from math import log

    return log(value)


def _ratio_note(value: float, base: float, unit: str) -> str:
    """What a day did against its trailing median, in words and figures."""
    times = value / base if base else float("nan")
    way = "times the" if times >= 1 else "of the"
    return (
        f"{value:,.8g} {unit}, against a median of {base:,.8g} over the {WINDOW} "
        f"days before it: {times:,.2f} {way} usual level."
    )


def _notable(
    days: list[str],
    values: list[float],
    unit: str,
    extra: Callable[[str, float], str] | None = None,
) -> list[dict[str, str]]:
    """The notable days of one dataset, each with a note read from the data.

    `extra` is given the day and what that day did against its trailing
    median, so a sentence it adds can agree with the figure it follows. It
    receives the ratio rather than computing its own: a note that says a value
    fell, beside a figure saying it rose, is worse than no note.
    """
    by_day = dict(zip(days, values))
    index = {day: position for position, day in enumerate(days)}
    chosen = {day for day in HALVINGS if day in by_day}
    chosen.update(_extreme_days(days, values))

    notes = []
    for day in sorted(chosen):
        position = index[day]
        window = values[max(0, position - WINDOW):position]
        base = statistics.median(window) if window else 0.0
        times = by_day[day] / base if base else float("nan")
        why = _ratio_note(by_day[day], base, unit)
        if day in HALVINGS:
            why = f"{HALVINGS[day]}. {why}"
        if extra is not None:
            said = extra(day, times)
            if said:
                why = f"{why} {said}"
        notes.append({"day": day, "note": why})
    return notes


def _amount_entry(totals: dict[str, float], counts: dict[str, int]) -> dict[str, Any]:
    days = sorted(totals)
    values = [float(totals[day]) for day in days]

    # The one thing a reader cannot see from this file alone: how the day's
    # value moved against how busy the chain was. Both figures, and no
    # explanation of why, which is not ours to give.
    #
    # The reading is only added where the two actually disagree. The same
    # clause on every halving once claimed a fall in value on two days whose
    # value rose, which is how a sentence that does not look at its own number
    # fails.
    position_of = {day: position for position, day in enumerate(days)}

    def extra(day: str, times: float) -> str:
        if day not in position_of or day not in counts:
            return ""
        position = position_of[day]
        if position == 0:
            return ""
        before = days[position - 1]
        if before not in counts:
            return ""
        said = (
            f"That day held {counts[day]:,} transactions against "
            f"{counts[before]:,} the day before"
        )
        if times < 1 and counts[day] > counts[before]:
            return f"{said}, so the fall in value is not a fall in activity."
        if times > 1 and counts[day] < counts[before]:
            return f"{said}, so the rise in value is not a rise in activity."
        return f"{said}."

    return {
        "file": daily_amounts.DAILY_AMOUNTS_JSON.name,
        "title": "On-chain amounts",
        "meaning": (
            "The total value of every output created on each UTC day, in BTC. "
            "Summed over every transaction in every main-chain block whose "
            "header timestamp falls on that day."
        ),
        "shape": (
            "A JSON object mapping a day, spelled YYYY-MM-DD, to that day's "
            "total as a number."
        ),
        "keywords": list(AMOUNTS_KEYWORDS),
        "fields": [
            {"name": "(key)", "unit": "date", "what": "the UTC day, YYYY-MM-DD"},
            {"name": "(value)", "unit": "BTC", "what": "the day's total output value"},
        ],
        "timezone": "UTC",
        "day_boundary": (
            "The block header's own timestamp, taken as a UTC day. A block is "
            "filed by when it says it was mined, not by when a transaction was "
            "broadcast."
        ),
        "coverage": _coverage(days),
        "produced_by": "datagen/src/daily_amounts.py",
        "source": "This project's own Bitcoin node, through its block files.",
        "verification": {
            "tool": "datagen/src/node_day.py",
            "compares": (
                "The same day recomputed from a running node's blocks, with no "
                "crawler, no block files and no databases taking part, against "
                "the published total. Compared exactly, in satoshi."
            ),
        },
        "license": CC0,
        "urls": _urls(daily_amounts.DAILY_AMOUNTS_JSON.name),
        "surprises": [
            "Gross output value, not value transferred. Change returning to "
            "the sender is counted, so the total is larger than what changed "
            "hands, often by a lot.",
            "Newly mined coins are counted: a coinbase transaction's outputs "
            "are outputs.",
            "A day with no blocks is absent rather than zero. After the "
            "genesis block on 2009-01-03 the next block came on 2009-01-09, so "
            "five days are missing and that is correct.",
            "The last day may still be in progress, and will be lower than it "
            "will end up.",
        ],
        "notable_days": _notable(days, values, "BTC", extra),
    }


def _tx_size_entry(buckets: dict[str, list[int]]) -> dict[str, Any]:
    days = sorted(buckets)
    totals = [float(sum(buckets[day])) for day in days]
    return {
        "file": daily_tx_size.DAILY_TX_SIZE_JSON.name,
        "title": "Transactions by value band",
        "meaning": (
            "How many main-chain transactions of each UTC day fell into each of "
            "eight value bands. A transaction is counted once, under the band "
            "its total output value falls into."
        ),
        "shape": (
            "A JSON array whose first element is the header row and whose "
            "remaining elements are one row per day: the day, then one count "
            "per band in header order. The bands are exhaustive and do not "
            "overlap -- each one begins where the last ended, the first at "
            "zero and the last unbounded above -- so a row's eight counts add "
            "up to every main-chain transaction of that day. That total is "
            "not published as a column: add the row."
        ),
        "keywords": list(TX_SIZE_KEYWORDS),
        "fields": (
            [{"name": "date", "unit": "date", "what": "the UTC day, YYYY-MM-DD"}]
            + [
                {
                    "name": bucket.label,
                    "unit": "transactions",
                    "what": (
                        f"transactions whose total output value is at least "
                        f"{bucket.lower:,} satoshi"
                        + (
                            ""
                            if bucket.upper is None
                            else f" and under {bucket.upper:,} satoshi"
                        )
                    ),
                }
                for bucket in daily_tx_size.BUCKETS
            ]
        ),
        "timezone": "UTC",
        "day_boundary": (
            "The block header's own timestamp, taken as a UTC day, the same as "
            "the amounts."
        ),
        "coverage": _coverage(days),
        "produced_by": "datagen/src/daily_tx_size.py",
        "source": "This project's own Bitcoin node, through its block files.",
        "verification": {
            "tool": "datagen/src/node_day.py",
            "compares": (
                "The same day's transactions re-banded from a running node's "
                "blocks, against the published counts, band by band. The bands "
                "are taken from this dataset, so a count cannot be checked "
                "against a band it was not filed under."
            ),
        },
        "license": CC0,
        "urls": _urls(daily_tx_size.DAILY_TX_SIZE_JSON.name),
        "surprises": [
            "The first element of the array is the header, not a day. A reader "
            "that treats every element as a row gets a row whose counts are "
            "the words of the header.",
            "A transaction is banded by its total output value, which is the "
            "sum of what it created, not what it moved to somebody else.",
            "Band bounds are in satoshi, the lower included and the upper "
            "excluded, so 0-0.001 BTC means strictly under 100,000 satoshi.",
            "Coinbase transactions are counted like any other.",
            "The last day may still be in progress.",
        ],
        "notable_days": _notable(days, totals, "transactions"),
    }


def _fees_entry(fees: dict[str, daily_fees.DayFees]) -> dict[str, Any]:
    days = sorted(fees)
    return {
        "file": daily_fees.DAILY_FEES_JSON.name,
        "title": "Transaction fees",
        "meaning": (
            "What people paid to have their transactions included on each UTC "
            "day: the fees of all main-chain transactions added up, and the "
            "median fee rate. A transaction's fee is the value it spends less "
            "the value it creates."
        ),
        "shape": "A JSON array of objects, one per day, in day order.",
        "keywords": list(FEES_KEYWORDS),
        "fields": [
            {"name": "date", "unit": "date", "what": "the UTC day, YYYY-MM-DD"},
            {"name": "fees", "unit": "BTC", "what": "all the day's fees added up"},
            {
                "name": "median_rate",
                "unit": "satoshi per virtual byte",
                "what": (
                    "half of the day's transactions paid this rate or less, each "
                    "counting once whatever its size; null on a day with no "
                    "transactions that could pay a fee"
                ),
            },
        ],
        "timezone": "UTC",
        "day_boundary": (
            "The block header's own timestamp, taken as a UTC day, the same as "
            "the amounts."
        ),
        "coverage": _coverage(days),
        "produced_by": "datagen/src/daily_fees.py",
        "source": (
            "This project's own Bitcoin node, through its block files and the "
            "undo files beside them, which hold the coins each block spent."
        ),
        "verification": {
            "tool": "datagen/src/node_day.py",
            "compares": (
                "The same day's fees and median rate worked out from the fee and "
                "the size a running node gives for each transaction, with no "
                "block files and no databases taking part. The total is compared "
                "exactly, in satoshi."
            ),
        },
        "license": CC0,
        "urls": _urls(daily_fees.DAILY_FEES_JSON.name),
        "surprises": [
            "Only what senders paid. The new coins a miner also receives for a "
            "block are not in it.",
            "In the median every transaction counts once, so it says what a "
            "typical transaction paid and not what most of the block space "
            "cost.",
            "A median of 0 is a real figure: in the first years most "
            "transactions paid nothing. Null is different: that day's blocks "
            "hold only mining rewards, which pay no fee.",
            "Each rate is rounded to three digits before the median is taken, "
            "so the median is good to three digits and no further.",
            "A virtual byte is a quarter of the transaction's weight, rounded "
            "up. For a transaction without witness data it is the same as a "
            "byte.",
            "The last day may still be in progress: its total will grow, and "
            "its median can move either way.",
        ],
        "notable_days": _notable(days, [fees[day].fees for day in days], "BTC"),
    }


def _coins_entry(coins: dict[str, DayCoins]) -> dict[str, Any]:
    days = sorted(coins)
    return {
        "file": daily_coins.DAILY_COINS_JSON.name,
        "title": "Coins created and spent",
        "meaning": (
            "How many coins the main-chain transactions of each UTC day created "
            "and how many they spent. A coin is one transaction output that can "
            "be spent, whatever it is worth. A payment uses up whole coins and "
            "makes new ones."
        ),
        "shape": "A JSON array of objects, one per day, in day order.",
        "keywords": list(COINS_KEYWORDS),
        "fields": [
            {"name": "date", "unit": "date", "what": "the UTC day, YYYY-MM-DD"},
            {
                "name": "created",
                "unit": "coins",
                "what": "outputs created that day that can be spent",
            },
            {
                "name": "spent",
                "unit": "coins",
                "what": "outputs spent that day, whenever they were created",
            },
        ],
        "timezone": "UTC",
        "day_boundary": (
            "The block header's own timestamp, taken as a UTC day, the same as "
            "the amounts."
        ),
        "coverage": _coverage(days),
        "produced_by": "datagen/src/daily_coins.py",
        "source": (
            "This project's own Bitcoin node, through its block files and the "
            "undo files beside them, which hold the coins each block spent."
        ),
        "verification": {
            "tool": "datagen/src/node_day.py",
            "compares": (
                "The same day's outputs and inputs counted in a running node's "
                "blocks, with no block files and no databases taking part, "
                "against both published counts. Compared exactly."
            ),
        },
        "license": CC0,
        "urls": _urls(daily_coins.DAILY_COINS_JSON.name),
        "surprises": [
            "These are numbers of coins, not amounts of bitcoin. A coin of one "
            "satoshi counts the same as a coin of a thousand bitcoin.",
            "More created than spent means that bitcoin was split into more "
            "coins that day; more spent than created means that coins were "
            "merged.",
            "Everything created less everything spent, from the first day to "
            "any other, is how many coins existed at the end of that day.",
            "Outputs that can never be spent are not counted: those that only "
            "carry data, those with a script longer than 10,000 bytes, and the "
            "one in the first block. This is the node's own rule. So a day can "
            "have many more outputs than coins created.",
            "A coin created and spent on the same day is in both counts, and "
            "the coins that pay a miner's reward are among those created.",
            "The last day may still be in progress.",
        ],
        "notable_days": _notable(
            days, [float(coins[day].created) for day in days], "coins created"
        ),
    }


def _addresses_entry(addresses: dict[str, daily_addresses.DayAddresses]) -> dict[str, Any]:
    days = sorted(addresses)
    ranges = [
        f"at least {max(bucket.lower, 1):,} satoshi"
        + ("" if bucket.upper is None else f" and under {bucket.upper:,} satoshi")
        for bucket in daily_tx_size.BUCKETS
    ]
    return {
        "file": daily_addresses.DAILY_ADDRESSES_JSON.name,
        "title": "Addresses by value",
        "meaning": (
            "How many addresses held bitcoin at the end of each UTC day, in "
            "eight bands by how much they held, and how much bitcoin the "
            "addresses of each band held together. What an address holds is "
            "everything it was ever paid less everything it spent."
        ),
        "shape": (
            "A JSON array whose first element is the header row and whose "
            "remaining elements are one row per day: the day, then the number "
            "of addresses in each of the eight bands, then the bitcoin they "
            "hold, in the same order. The bands do not overlap, so the eight "
            "numbers of addresses add up to every address that holds anything, "
            "and the eight amounts to all the bitcoin there is to spend."
        ),
        "keywords": list(ADDRESSES_KEYWORDS),
        "fields": (
            [{"name": "date", "unit": "date", "what": "the UTC day, YYYY-MM-DD"}]
            + [
                {"name": name, "unit": "addresses", "what": f"addresses that held {held}"}
                for name, held in zip(daily_addresses.ADDRESSES_COLUMNS, ranges)
            ]
            + [
                {
                    "name": name, "unit": "BTC",
                    "what": f"what the addresses that held {held} held together",
                }
                for name, held in zip(daily_addresses.BITCOIN_COLUMNS, ranges)
            ]
        ),
        "timezone": "UTC",
        "day_boundary": (
            "The block header's own timestamp, taken as a UTC day, except that "
            "a day never goes back: a block that states an earlier day than a "
            "block before it on the chain is counted on the later day."
        ),
        "coverage": _coverage(days),
        "produced_by": "datagen/src/daily_addresses.py",
        "source": (
            "This project's own Bitcoin node, through its block files and the "
            "undo files beside them, which hold the coins each block spent."
        ),
        "verification": {
            "tool": None,
            "compares": (
                "The bitcoin of all bands together was compared by hand, when "
                "the dataset was first made, with the value of all unspent coins "
                "a running node gives at the same block: equal to the satoshi. "
                "How it is split between the bands is not checked against a node, "
                "because a node lists coins and not addresses. Every run stops if "
                "an address would hold less than nothing."
            ),
        },
        "license": CC0,
        "urls": _urls(daily_addresses.DAILY_ADDRESSES_JSON.name),
        "surprises": [
            "An address is not a person. One person can have many addresses, "
            "and one address of an exchange can hold the bitcoin of many people.",
            "The first element of the array is the header, not a day.",
            "These are balances at the end of a day, not what happened during "
            "it, so days must not be added up.",
            "Two outputs belong to the same address when their scripts are the "
            "same. Old coins paid to a bare public key are counted too, "
            "although such a script has no address, and one key used in two "
            "kinds of address counts as two.",
            "Addresses that hold nothing are not counted, so the number can fall.",
            "Bitcoin that can never be spent by the node's own rule is left out, "
            "such as the reward of the first block. Bitcoin whose keys are lost "
            "is included, because nobody can tell.",
            "Around midnight a block can be on another day here than in the "
            "other files, because a day never goes back here.",
            "The last day may still be in progress, and its numbers can move "
            "either way.",
        ],
        "notable_days": _notable(
            days, [float(sum(addresses[day].addresses)) for day in days],
            "addresses that hold bitcoin",
        ),
    }


def _price_entry(records: list[dict[str, Any]]) -> dict[str, Any]:
    days = [str(record["timestamp"])[:10] for record in records]
    closes = [float(record["close"]) for record in records]
    return {
        "file": daily_price.DAILY_PRICE_JSON.name,
        "title": "Daily price",
        "meaning": (
            "One daily candle per UTC day: the open, high, low and close of "
            "BTCUSDT on Binance, and the volume traded."
        ),
        "shape": "A JSON array of objects, one per day, in day order.",
        "keywords": list(PRICE_KEYWORDS),
        "fields": [
            {"name": "timestamp", "unit": "date", "what": "the UTC day, YYYY-MM-DD"},
            {"name": "open", "unit": "USDT per BTC", "what": "first trade of the day"},
            {"name": "high", "unit": "USDT per BTC", "what": "highest trade of the day"},
            {"name": "low", "unit": "USDT per BTC", "what": "lowest trade of the day"},
            {"name": "close", "unit": "USDT per BTC", "what": "last trade of the day"},
            {
                "name": "volume",
                "unit": "BTC",
                "what": "how much bitcoin traded, the kline's base-asset volume",
            },
        ],
        "timezone": "UTC",
        "day_boundary": "Binance's own 1d kline boundary, which is midnight UTC.",
        "coverage": _coverage(days),
        "produced_by": "datagen/src/daily_price.py",
        "source": (
            "Binance, symbol BTCUSDT, interval 1d, from the public API. Not "
            "this project's node: a price is not on the chain."
        ),
        "verification": {
            "tool": None,
            "compares": (
                "Nothing here checks this against a node, because a node does "
                "not know prices. It is republished as Binance served it."
            ),
        },
        "license": NOT_OURS,
        "license_note": PRICE_TERMS,
        "urls": _urls(daily_price.DAILY_PRICE_JSON.name),
        "surprises": [
            "The quote currency is USDT, not US dollars. The two are close and "
            "are not the same thing.",
            "Volume counts bitcoin, not money: it is the kline's base-asset "
            "volume.",
            "The history starts where Binance's BTCUSDT market does, in August "
            "2017, so it is far shorter than the on-chain files beside it.",
            "BTC_pulse does not license this file, nor the forecasts worked out "
            "from it in daily_range_forecast.json and daily_range_forecast_2.json.",
            "The last day may still be in progress.",
        ],
        "notable_days": _notable(days, closes, "USDT per BTC"),
    }


def _range_forecast_entry(
    forecasts: dict[str, Forecast], *, file: str, title: str, which: str,
    produced_by: str, rule: list[str],
) -> dict[str, Any]:
    """One rule's forecasts. `which` tells it from the others and `rule` states it."""
    return {
        "file": file,
        "title": title,
        "meaning": (
            f"The chance {which} gives each UTC day of travelling further "
            "than usual, and whether the day then did. How far a day travels is "
            "ln(high / low) of its candle in daily_price.json, and usual is the "
            f"median of the {USUAL_DAYS} days before it."
        ),
        "shape": "A JSON array of objects, one per day, in day order.",
        "keywords": list(RANGE_FORECAST_KEYWORDS),
        "fields": [
            {"name": "date", "unit": "date", "what": "the UTC day, YYYY-MM-DD"},
            {
                "name": "chance",
                "unit": "probability, 0 to 1",
                "what": "the chance that the day travels further than usual",
            },
            {
                "name": "further",
                "unit": "true or false",
                "what": "whether it did; null while the day is still in progress",
            },
        ],
        "timezone": "UTC",
        "day_boundary": "Binance's own 1d kline boundary, which is midnight UTC.",
        "coverage": _coverage(sorted(forecasts)),
        "produced_by": produced_by,
        "source": (
            "The candles in daily_price.json, which are Binance's, and the "
            "calendar."
        ),
        "verification": {
            "tool": None,
            "compares": (
                "A test works out every chance and every result again from the "
                "published prices and compares them with the file."
            ),
        },
        "license": NOT_OURS,
        "license_note": FROM_PRICE_TERMS,
        "urls": _urls(file),
        "surprises": [
            "It says nothing about up or down: a day that travels far can be a "
            "fall or a rise.",
            *rule,
            "The chance for a day uses only the days before it, and is written "
            "in the first hours of that day, or later if the hourly run was "
            "down. A chance that is written is never changed, so the history of "
            "the file shows when it was made.",
        ],
        "notable_days": [],
    }


def _first_forecast_entry(forecasts: dict[str, Forecast]) -> dict[str, Any]:
    chances = ", ".join(
        f"{chance:.2f} for a {'weekend day' if kind.weekend else 'weekday'} after "
        f"{'wild' if kind.after_wild_weeks else 'calm'} weeks"
        for kind, chance in daily_range_forecast.CHANCES.items()
    )
    return _range_forecast_entry(
        forecasts,
        file=daily_range_forecast.DAILY_RANGE_FORECAST_JSON.name,
        title="Chance of a wide day",
        which="a fixed rule",
        produced_by="datagen/src/daily_range_forecast.py",
        rule=[
            f"The rule never changes: {chances}. The weeks are wild when the "
            f"median of the last {daily_range_forecast.RECENT_DAYS} days is above "
            "the usual distance, and calm otherwise.",
            f"It is scored from {daily_range_forecast.SCORED_FROM}. The days "
            "before that are published and not scored. Whether it works is "
            "decided on two dates only, after 364 and after 1,092 scored days.",
        ],
    )


def _second_forecast_entry(forecasts: dict[str, Forecast]) -> dict[str, Any]:
    weights = " + ".join(
        f"{weight:.2f} d{days}" for days, weight in daily_range_forecast_2.WEIGHTS.items()
    )
    return _range_forecast_entry(
        forecasts,
        file=daily_range_forecast_2.DAILY_RANGE_FORECAST_2_JSON.name,
        title="Chance of a wide day, second rule",
        which="a second fixed rule, a finer one,",
        produced_by="datagen/src/daily_range_forecast_2.py",
        rule=[
            "The rule never changes: the chance is 1 / (1 + exp(-z)), where z = "
            f"{daily_range_forecast_2.START:.2f} + {weights}, less "
            f"{-daily_range_forecast_2.WEEKEND:.2f} on a Saturday or Sunday. d1, d7 "
            "and d28 are the average of ln(distance) over the last 1, 7 and 28 days, "
            "less ln(usual distance).",
            f"It is scored from {daily_range_forecast_2.SCORED_FROM}, against the rule "
            "of daily_range_forecast.json. The days before that are published and not "
            "scored. Whether it says more is decided on one date only, after 1,092 "
            "scored days.",
        ],
    )


def _urls(file: str) -> dict[str, str]:
    return {
        "live": f"{LIVE_BASE}/{file}",
        "pinned": PINNED_TEMPLATE.format(commit="{commit}", file=file),
    }


def _mirrors(file: str, license: str) -> list[dict[str, str]]:
    """Where else this dataset is served, which is nowhere unless it is ours.

    A copy elsewhere is a copy published under a licence, so the series this
    project grants nothing over has none, whatever `MIRRORED` says -- the same fact that keeps it out of
    the export, said once more where a reader of the catalogue meets it. The
    list is empty rather than absent, so the absence is a statement a test can
    hold rather than a key somebody forgot.
    """
    if license == NOT_OURS or file not in MIRRORED:
        return []
    return [{
        "host": MIRROR_HOST,
        "url": f"{MIRROR_BASE}/viewer/{file.removesuffix('.json')}",
    }]


def build(
    *,
    totals: dict[str, float] | None = None,
    buckets: dict[str, list[int]] | None = None,
    fees: dict[str, daily_fees.DayFees] | None = None,
    coins: dict[str, DayCoins] | None = None,
    addresses: dict[str, daily_addresses.DayAddresses] | None = None,
    records: list[dict[str, Any]] | None = None,
    forecasts: dict[str, Forecast] | None = None,
    second_forecasts: dict[str, Forecast] | None = None,
    written: datetime,
) -> dict[str, Any]:
    """The catalogue, computed from the published datasets.

    The datasets may be passed in, which is how a test builds a
    catalogue of its own fixtures without touching the real files.

    `written` is when those datasets were written. It is required and has no
    default, because this function reads the data and cannot know when it
    arrived: a wall-clock default would not be a convenience but a wrong
    answer, letting anything that merely rebuilds the descriptions claim to
    have written data it only read. `publish` is what supplies it. A clock
    handed in also makes the catalogue the same bytes twice, which every
    byte-for-byte test of this file and of the page stating it rests on.
    """
    totals = daily_amounts.load_totals() if totals is None else totals
    buckets = daily_tx_size.load_buckets() if buckets is None else buckets
    fees = daily_fees.load_fees() if fees is None else fees
    coins = daily_coins.load_coins() if coins is None else coins
    addresses = daily_addresses.load_addresses() if addresses is None else addresses
    records = daily_price.load_records() if records is None else records
    forecasts = daily_range_forecast.load_forecasts() if forecasts is None else forecasts
    if second_forecasts is None:
        second_forecasts = daily_range_forecast_2.load_forecasts()
    counts = {day: sum(row) for day, row in buckets.items()}

    datasets = [
        _amount_entry(totals, counts),
        _tx_size_entry(buckets),
        _fees_entry(fees),
        _coins_entry(coins),
        _addresses_entry(addresses),
        _price_entry(records),
        _first_forecast_entry(forecasts),
        _second_forecast_entry(second_forecasts),
    ]
    # Filled from each entry's own licence rather than written beside it, so
    # that a dataset cannot come to claim a copy elsewhere while saying this
    # project grants nothing over it.
    for entry in datasets:
        entry["mirrors"] = _mirrors(entry["file"], entry["license"])

    return {
        "about": ABOUT,
        # When the datasets beside this file were written.
        #
        # It is here because nothing else can say it. The obvious source is
        # the `last-modified` header of a dataset, and it is wrong: GitHub
        # Pages stamps every file with the time the site was deployed, so a
        # commit that changes one line of CSS makes a week-old dataset look
        # minutes old. A reader cannot tell a live sync from a dead one that
        # way, which is the one thing the figure is for.
        #
        # Normalised to UTC whatever clock was handed in, so that a sync on a
        # machine set to local time does not publish an hour that means
        # nothing without knowing which machine wrote it.
        "generated": written.astimezone(timezone.utc).strftime(STAMP_FORMAT),
        "repository": f"https://github.com/{REPOSITORY}",
        "archive": ARCHIVE_URL,
        "pinned_url_template": PINNED_TEMPLATE.format(
            commit="{commit}", file="{file}"
        ),
        "notable_days_how_chosen": HOW_CHOSEN,
        "datasets": datasets,
    }


def _schema_for(entry: dict[str, Any]) -> dict[str, Any]:
    """A JSON Schema for one dataset, built from what the catalogue says.

    Built from the entry rather than written beside it so that the two cannot
    describe different files: the band labels a schema insists on are the
    labels the catalogue lists, which are the labels the dataset was written
    with.
    """
    day = r"^\d{4}-\d{2}-\d{2}$"
    base = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": entry["title"],
        "description": entry["meaning"],
    }
    if entry["file"] == "daily_amounts.json":
        return {
            **base,
            "type": "object",
            "propertyNames": {"pattern": day},
            "additionalProperties": {"type": "number", "minimum": 0},
            "minProperties": 1,
        }
    if entry["file"] in ("daily_tx_size.json", "daily_addresses.json"):
        labels = [field["name"] for field in entry["fields"]]
        return {
            **base,
            "type": "array",
            "minItems": 2,
            "prefixItems": [
                {
                    "type": "array",
                    "minItems": len(labels),
                    "maxItems": len(labels),
                    "prefixItems": [{"const": label} for label in labels],
                },
            ],
            "items": {
                "type": "array",
                "minItems": len(labels),
                "maxItems": len(labels),
                "prefixItems": (
                    [{"type": "string", "pattern": day}]
                    + [
                        {
                            "type": "number" if field["unit"] == "BTC" else "integer",
                            "minimum": 0,
                        }
                        for field in entry["fields"][1:]
                    ]
                ),
            },
        }
    if entry["file"] == "daily_fees.json":
        return {
            **base,
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": [field["name"] for field in entry["fields"]],
                "additionalProperties": False,
                "properties": {
                    "date": {"type": "string", "pattern": day},
                    "fees": {"type": "number", "minimum": 0},
                    "median_rate": {"type": ["number", "null"], "minimum": 0},
                },
            },
        }
    if entry["file"] == "daily_coins.json":
        return {
            **base,
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": [field["name"] for field in entry["fields"]],
                "additionalProperties": False,
                "properties": {
                    "date": {"type": "string", "pattern": day},
                    "created": {"type": "integer", "minimum": 0},
                    "spent": {"type": "integer", "minimum": 0},
                },
            },
        }
    chances = {
        "daily_range_forecast.json": {"enum": sorted(daily_range_forecast.CHANCES.values())},
        "daily_range_forecast_2.json": {"type": "number", "minimum": 0, "maximum": 1},
    }
    if entry["file"] in chances:
        return {
            **base,
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": [field["name"] for field in entry["fields"]],
                "additionalProperties": False,
                "properties": {
                    "date": {"type": "string", "pattern": day},
                    "chance": chances[entry["file"]],
                    "further": {"type": ["boolean", "null"]},
                },
            },
        }
    return {
        **base,
        "type": "array",
        "minItems": 1,
        "items": {
            "type": "object",
            "required": [field["name"] for field in entry["fields"]],
            "properties": {
                "timestamp": {"type": "string", "pattern": day},
                **{
                    name: {"type": "number", "minimum": 0}
                    for name in ("open", "high", "low", "close", "volume")
                },
            },
        },
    }


def schemas(catalogue: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """One schema per dataset, by the file name it belongs to."""
    return {
        entry["file"].replace(".json", ".schema.json"): _schema_for(entry)
        for entry in catalogue["datasets"]
    }


def carried_over(path: str | Path = DEFAULT_PATH) -> datetime:
    """When the catalogue already at `path` says its datasets were written.

    Raises rather than falling back to the clock when there is nothing to
    carry. The clock answers a different question -- when somebody ran a
    command -- and the answer it gives is indistinguishable from the right
    one once it is in the file.
    """
    with open(path, encoding="utf-8") as handle:
        stamp = json.load(handle).get("generated")
    if not isinstance(stamp, str):
        raise ValueError(
            f"{path} does not say when its datasets were written, so there is "
            "nothing to carry forward; the pass that writes them is the one "
            "that passes a clock to publish()"
        )
    return datetime.strptime(stamp, STAMP_FORMAT).replace(tzinfo=timezone.utc)


def publish(
    path: str | Path = DEFAULT_PATH,
    schema_dir: str | Path = SCHEMA_DIR,
    *,
    catalogue: dict[str, Any] | None = None,
    written: datetime | None = None,
) -> dict[str, Any]:
    """Write the catalogue and the schemas, and return the catalogue.

    `written` is when the datasets were written, and only the pass that wrote
    them may give it -- `pipeline.publish_datasets` does, from its own clock,
    because it is the one place that knows. Left out, the stamp already at
    `path` is carried forward: a catalogue rebuilt because the descriptions
    changed, or regenerated after a merge took the data from somewhere else,
    describes data it did not write and may not claim a sync that never
    happened.

    That is not hypothetical. On 2026-12-24 a merge took the datasets from
    `main` and left this file's stamp a day behind them; the dashboard read
    the field correctly and told every reader "synced 18h ago". No test
    caught it and none could, because nothing else in the tree knows the
    answer to compare against.

    A catalogue handed in is written as it stands, stamp and all: it was
    built by a caller that had already said what time to put in it. Handing
    in both is refused rather than resolved, because one of the two would
    have to be ignored and the file would not say which.
    """
    if catalogue is not None and written is not None:
        raise TypeError(
            "a catalogue handed in already carries the time its datasets were "
            "written; pass `written` only when this call is to build one"
        )
    if catalogue is None:
        catalogue = build(
            written=carried_over(path) if written is None else written
        )
    write_json_file(path, catalogue)

    directory = Path(schema_dir)
    directory.mkdir(parents=True, exist_ok=True)
    for name, schema in schemas(catalogue).items():
        write_json_file(directory / name, schema)
    return catalogue


def load(path: str | Path = DEFAULT_PATH) -> dict[str, Any]:
    """Read the catalogue back, for anything that checks it."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main() -> None:
    """Rebuild the catalogue from the datasets that are committed now.

    For a merge, or for a change to the descriptions: it writes no dataset,
    so it is in no position to say when the datasets were written, and
    carries forward the stamp of whichever sync did. `python -m datagen
    datasets` is the other door, the one a sync goes through, and that one
    writes the data and says so.
    """
    catalogue = publish()
    print(f"{len(catalogue['datasets'])} datasets described in {DEFAULT_PATH}")
    print(f"written {catalogue['generated']}, by the run that wrote the data")


if __name__ == "__main__":
    main()
