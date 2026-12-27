"""Write, read and validate the number of coins created and spent per day.

This is the only sanctioned way to read ``daily_coins.json``.

The expected payload is a JSON array with one object per UTC day:

    [
        {"date": "2009-01-09", "created": 14, "spent": 0},
        ...
        {"date": "2017-12-22", "created": 1051050, "spent": 761980},
        ...
    ]

A coin is one output that somebody can spend, whatever it is worth. Both counts
must be non-negative whole numbers. Days must be spelled exactly ``YYYY-MM-DD``,
must not repeat, and must be in ascending order. Gaps are legitimate: a day is
there only if the chain has blocks on it.

**No day may end with more coins spent than were ever created.** That cannot
happen on the chain, and it is what a missing stretch of days looks like from
here, so a dataset where it does is refused.

**A row that cannot be read raises; it does not disappear.** A day dropped in
silence leaves no trace, because the number of days is not known ahead of time.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from datagen import paths
from datagen.coins_database import DayCoins
from datagen.paths import DAILY_COINS_JSON
from datagen.validation import (
    as_non_negative_count,
    read_json_file,
    validate_day,
    write_json_file,
)

DEFAULT_PATH = str(DAILY_COINS_JSON)
FIELDS = ("date", "created", "spent")


def load_coins(path: str | Path = DEFAULT_PATH) -> dict[str, DayCoins]:
    """Read and validate the dataset as a day -> counts mapping, ordered by day.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload does not match the expected schema.
    """
    return _validate_payload(read_json_file(path, what="Daily coins file"), path)


def publish(path: str | Path = DEFAULT_PATH) -> dict[str, DayCoins]:
    """Write the dataset from the aggregated counts, and return what was written.

    The rows are validated before anything is written, with the same rules
    applied when the file is read back, so a count this module would refuse to
    load never reaches the file.
    """
    payload = [dict(zip(FIELDS, row)) for row in _rows_from_database()]
    validated = _validate_payload(payload, "the aggregated coins")
    write_json_file(path, payload)
    return validated


def _rows_from_database() -> list[tuple[str, int, int]]:
    """The day, the coins created and the coins spent, in day order."""
    database = paths.coins_db()
    if not database.is_file():
        raise FileNotFoundError(
            f"no coins database at {database}. The block databases have to be "
            f"aggregated before this dataset can be published from them."
        )

    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        return connection.execute(
            "SELECT date, created, spent FROM days ORDER BY date"
        ).fetchall()
    finally:
        connection.close()


def _validate_payload(payload: Any, path: str | Path) -> dict[str, DayCoins]:
    if not isinstance(payload, list):
        raise ValueError(
            f"Daily coins payload in {path} must be a JSON array of objects, "
            f"got {type(payload).__name__}."
        )
    if not payload:
        raise ValueError(f"Daily coins payload in {path} is empty.")

    validated: dict[str, DayCoins] = {}
    previous_day: str | None = None
    left = 0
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

        coins = DayCoins(
            created=as_non_negative_count(row["created"], where=f"Day '{day}' created"),
            spent=as_non_negative_count(row["spent"], where=f"Day '{day}' spent"),
        )
        left += coins.created - coins.spent
        if left < 0:
            raise ValueError(
                f"By the end of day '{day}' {-left} more coins are spent than were "
                f"ever created, so days before it are missing or wrong."
            )
        validated[day] = coins

    return validated
