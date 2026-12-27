"""Write, read and validate the daily transaction fees.

This is the only sanctioned way to read ``daily_fees.json``.

The expected payload is a JSON array with one object per UTC day:

    [
        {"date": "2009-01-03", "fees": 0.0, "median_rate": null},
        ...
        {"date": "2017-12-22", "fees": 1495.94647734, "median_rate": 1000.0},
        ...
    ]

``fees`` is what all the day's transactions paid, in BTC. ``median_rate`` is the
fee rate of the transaction in the middle, in satoshi per virtual byte, each
transaction counting once.

**A day with no median is not a day with a median of zero.** Zero means that at
least half of the transactions paid nothing, which was usual in the first years.
Null means there was nothing to pay a fee: the day's blocks hold only mining
rewards. So a day without a median cannot have fees, and one that has is refused.

Days must be spelled exactly ``YYYY-MM-DD``, must not repeat, and must be in
ascending order. Gaps are legitimate: a day is there only if the chain has
blocks on it.

**A row that cannot be read raises; it does not disappear.** A day dropped in
silence leaves no trace, because the number of days is not known ahead of time.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, NamedTuple

from datagen import paths
from datagen.paths import DAILY_FEES_JSON
from datagen.validation import (
    as_non_negative_number,
    read_json_file,
    validate_day,
    write_json_file,
)

DEFAULT_PATH = str(DAILY_FEES_JSON)
FIELDS = ("date", "fees", "median_rate")

SATOSHI_PER_BTC = 100_000_000
# The database keeps a rate in satoshi per 1000 virtual bytes.
VIRTUAL_BYTES_PER_STORED_RATE = 1_000


class DayFees(NamedTuple):
    """One day: the fees in BTC, and the median rate in satoshi per virtual byte."""

    fees: float
    median_rate: float | None


def load_fees(path: str | Path = DEFAULT_PATH) -> dict[str, DayFees]:
    """Read and validate the dataset as a day -> fees mapping, ordered by day.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload does not match the expected schema.
    """
    return _validate_payload(read_json_file(path, what="Daily fees file"), path)


def publish(path: str | Path = DEFAULT_PATH) -> dict[str, DayFees]:
    """Write the dataset from the aggregated fees, and return what was written.

    The rows are validated before anything is written, with the same rules
    applied when the file is read back, so a figure this module would refuse to
    load never reaches the file.
    """
    payload = [
        dict(zip(FIELDS, (day, *fees))) for day, fees in fees_from_database().items()
    ]
    validated = _validate_payload(payload, "the aggregated fees")
    write_json_file(path, payload)
    return validated


def fees_from_database() -> dict[str, DayFees]:
    """Read the per-day fees the aggregation keeps, in the units published."""
    database = paths.fees_db()
    if not database.is_file():
        raise FileNotFoundError(
            f"no fees database at {database}. The block databases have to be "
            f"aggregated before this dataset can be published from them."
        )

    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT date, satoshi, median_rate FROM days ORDER BY date"
        ).fetchall()
    finally:
        connection.close()
    return {
        day: DayFees(
            fees=satoshi / SATOSHI_PER_BTC,
            median_rate=None if rate is None else rate / VIRTUAL_BYTES_PER_STORED_RATE,
        )
        for day, satoshi, rate in rows
    }


def _validate_payload(payload: Any, path: str | Path) -> dict[str, DayFees]:
    if not isinstance(payload, list):
        raise ValueError(
            f"Daily fees payload in {path} must be a JSON array of objects, "
            f"got {type(payload).__name__}."
        )
    if not payload:
        raise ValueError(f"Daily fees payload in {path} is empty.")

    validated: dict[str, DayFees] = {}
    previous_day: str | None = None
    for index, row in enumerate(payload):
        where = f"Entry {index}"
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError(
                f"{where} must be an object with exactly the fields {list(FIELDS)}; "
                f"got {row!r}."
            )
        day = validate_day(row["date"], where=where, field="date")
        if previous_day is not None and day <= previous_day:
            raise ValueError(
                f"{where} day '{day}' does not come after the previous entry's "
                f"'{previous_day}'; days must be in ascending order and not repeat."
            )
        previous_day = day

        fees = as_non_negative_number(row["fees"], where=f"Day '{day}' fees")
        rate = row["median_rate"]
        if rate is not None:
            rate = as_non_negative_number(rate, where=f"Day '{day}' median_rate")
        elif fees > 0:
            raise ValueError(f"Day '{day}' has fees of {fees} BTC and no median_rate.")
        validated[day] = DayFees(fees, rate)

    return validated
