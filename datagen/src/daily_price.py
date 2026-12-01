"""Load and validate the published BTC daily OHLCV dataset.

This is the only sanctioned way to read ``daily_price.json``. Nothing above this
layer should parse it by hand: a hand-rolled parser is how a contaminated
dataset once reached the models with 5 usable values out of 6534 and exit
code 0.

The expected payload is a non-empty JSON array of objects:

    {
        "timestamp": "2017-08-17",
        "open": 4261.48,
        "high": 4485.39,
        "low": 4200.74,
        "close": 4285.08,
        "volume": 795.150377
    }

Every record must carry a ``timestamp`` normalized as ``YYYY-MM-DD``. The OHLC
fields must be finite and strictly positive. ``volume`` may be zero, but must be
finite and non-negative. Timestamps must be unique.

Validation is deliberately free of pandas: the field checks live in
``datagen.validation`` and work on plain records, so the generator can check
what it writes without pulling the analysis stack in. Only the frame-building
step at the bottom of this module needs pandas.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from datagen.paths import DAILY_PRICE_JSON
from datagen.validation import (
    DAY_FORMAT,
    as_non_negative_number,
    as_positive_number,
    read_json_file,
    validate_day,
)

DEFAULT_PATH = str(DAILY_PRICE_JSON)
OHLC_FIELDS: tuple[str, ...] = ("open", "high", "low", "close")
VOLUME_FIELD = "volume"
PRICE_FIELDS: tuple[str, ...] = (*OHLC_FIELDS, VOLUME_FIELD)
REQUIRED_FIELDS: tuple[str, ...] = ("timestamp", *PRICE_FIELDS)


def load_records(path: str | Path = DEFAULT_PATH) -> list[dict[str, Any]]:
    """Read and validate the dataset, returning plain records in file order.

    The pandas-free entry point. Use it to check a file, or from code that has
    no business holding a DataFrame.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload does not match the expected schema.
    """
    payload = read_json_file(path, what="Daily price file")
    return _validate_payload(payload, path)


def load(path: str | Path = DEFAULT_PATH) -> pd.DataFrame:
    """Load the validated dataset into a timestamp-indexed DataFrame.

    Returns:
        A ``pandas.DataFrame`` indexed by ``timestamp``, sorted ascending, with
        numeric ``open``, ``high``, ``low``, ``close`` and ``volume`` columns.
    """
    return _build_frame(load_records(path))


def load_timestamps(path: str | Path = DEFAULT_PATH) -> pd.DatetimeIndex:
    """Return the validated timestamp index."""
    return load(path).index


def load_open(path: str | Path = DEFAULT_PATH) -> pd.Series:
    """Return the validated ``open`` series."""
    return _load_field(path, "open")


def load_high(path: str | Path = DEFAULT_PATH) -> pd.Series:
    """Return the validated ``high`` series."""
    return _load_field(path, "high")


def load_low(path: str | Path = DEFAULT_PATH) -> pd.Series:
    """Return the validated ``low`` series."""
    return _load_field(path, "low")


def load_close(path: str | Path = DEFAULT_PATH) -> pd.Series:
    """Return the validated ``close`` series."""
    return _load_field(path, "close")


def load_volume(path: str | Path = DEFAULT_PATH) -> pd.Series:
    """Return the validated ``volume`` series."""
    return _load_field(path, "volume")


def _load_field(path: str | Path, field_name: str) -> pd.Series:
    return load(path)[field_name]


def _validate_payload(payload: Any, path: str | Path) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValueError(
            f"Daily price payload in {path} must be a JSON array of objects, "
            f"got {type(payload).__name__}."
        )
    if not payload:
        raise ValueError(f"Daily price payload in {path} is empty.")

    validated_rows: list[dict[str, Any]] = []
    seen_timestamps: set[str] = set()
    for index, row in enumerate(payload):
        validated_row = _validate_row(row, index)
        timestamp = validated_row["timestamp"]
        if timestamp in seen_timestamps:
            raise ValueError(f"Duplicate timestamp '{timestamp}' found at entry {index}.")
        seen_timestamps.add(timestamp)
        validated_rows.append(validated_row)

    return validated_rows


def _validate_row(row: Any, index: int) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError(f"Entry {index} must be a JSON object, got {type(row).__name__}.")

    missing_fields = [field for field in REQUIRED_FIELDS if field not in row]
    if missing_fields:
        raise ValueError(f"Entry {index} is missing required fields: {', '.join(missing_fields)}.")

    validated_row: dict[str, Any] = {
        "timestamp": validate_day(row["timestamp"], where=f"Entry {index}", field="timestamp"),
    }
    for field_name in OHLC_FIELDS:
        validated_row[field_name] = as_positive_number(
            row[field_name], where=f"Entry {index} field '{field_name}'"
        )
    validated_row[VOLUME_FIELD] = as_non_negative_number(
        row[VOLUME_FIELD], where=f"Entry {index} field '{VOLUME_FIELD}'"
    )

    return validated_row


def _build_frame(records: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame.from_records(records)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], format=DAY_FORMAT)
    frame = frame.sort_values("timestamp")
    frame = frame.set_index("timestamp")
    frame.index.name = "timestamp"
    return frame
