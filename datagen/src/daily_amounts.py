"""Load and validate the published daily on-chain amount totals.

This is the only sanctioned way to read ``daily_amounts.json``.

The expected payload is a non-empty JSON object mapping a UTC day to the total
value of that day's main-chain outputs, in BTC:

    {
        "2009-01-03": 50.0,
        "2009-01-09": 350.0,
        ...
    }

Totals must be finite and non-negative. Days must be spelled exactly
``YYYY-MM-DD`` and must not repeat.

**A total that cannot be read raises; it does not disappear.** A day dropped in
silence leaves no trace, because the number of days is not known ahead of time:
a short dataset cannot be told apart from a short history. That is how a damaged
export once passed as 5 usable days out of 6534, with exit code 0.

**Gaps are legitimate and are not an error.** The dataset holds a day only if
the chain has blocks on it, and the real history has a hole: after the genesis
block on 2009-01-03 the next block was mined on 2009-01-09, so the five days
between are absent. A contiguity check here would reject the real dataset.

Validation is pandas-free, so a file can be checked without the analysis stack.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any

from datagen import paths
from datagen.amounts_database import TOTALS_VIEW
from datagen.paths import DAILY_AMOUNTS_JSON
from datagen.validation import (
    DAY_FORMAT,
    as_non_negative_number,
    read_json_file,
    reject_duplicate_keys,
    validate_day,
    write_json_file,
)

if TYPE_CHECKING:  # pragma: no cover - import-time typing only
    import pandas as pd

DEFAULT_PATH = str(DAILY_AMOUNTS_JSON)
AMOUNT_NAME = "amount"


def load_totals(path: str | Path = DEFAULT_PATH) -> dict[str, float]:
    """Read and validate the dataset as a day -> total mapping, ordered by day.

    The pandas-free entry point.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload does not match the expected schema.
    """
    payload = read_json_file(
        path, what="Daily amounts file", object_pairs_hook=reject_duplicate_keys
    )
    return _validate_payload(payload, path)


def load(path: str | Path = DEFAULT_PATH) -> "pd.Series":
    """Load the validated totals as a day-indexed Series of BTC amounts.

    Returns:
        A ``pandas.Series`` named ``amount``, indexed by ``date`` as a
        ``DatetimeIndex`` sorted ascending.
    """
    import pandas as pd

    totals = load_totals(path)
    index = pd.to_datetime(pd.Index(list(totals)), format=DAY_FORMAT)
    index.name = "date"
    return pd.Series(list(totals.values()), index=index, name=AMOUNT_NAME, dtype="float64")


def load_days(path: str | Path = DEFAULT_PATH) -> list[str]:
    """Return just the validated days, ordered, as ``YYYY-MM-DD`` strings."""
    return list(load_totals(path))


def _validate_payload(payload: Any, path: str | Path) -> dict[str, float]:
    if not isinstance(payload, dict):
        raise ValueError(
            f"Daily amounts payload in {path} must be a JSON object mapping day to "
            f"total, got {type(payload).__name__}."
        )
    if not payload:
        raise ValueError(f"Daily amounts payload in {path} is empty.")

    validated: dict[str, float] = {}
    for index, (key, value) in enumerate(payload.items()):
        day = validate_day(key, where=f"Key {index}")
        validated[day] = as_non_negative_number(value, where=f"Day '{day}' total")

    return {day: validated[day] for day in sorted(validated)}


def publish(path: str | Path = DEFAULT_PATH) -> dict[str, float]:
    """Write the dataset from the aggregated totals, and return what was written.

    The totals are validated before anything is published, with the same rules
    applied when the file is read back, so a figure this module would refuse to
    load never reaches the file.
    """
    validated = _validate_payload(totals_from_database(), "the aggregated totals")
    write_json_file(path, validated)
    return validated


def totals_from_database() -> dict[str, float]:
    """Read the per-day totals the aggregation keeps, in BTC."""
    database = paths.amounts_db()
    if not database.is_file():
        raise FileNotFoundError(
            f"no totals database at {database}. The block databases have to be "
            f"aggregated before this dataset can be published from them."
        )

    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        return dict(connection.execute(f"SELECT date, amount FROM {TOTALS_VIEW};"))
    finally:
        connection.close()
