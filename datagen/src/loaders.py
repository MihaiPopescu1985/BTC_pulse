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

Validation is deliberately free of pandas: it works on plain records, so the
generator can check what it writes without pulling the analysis stack in. Only
the frame-building step at the bottom of this module needs pandas.
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from src.paths import DAILY_PRICE_JSON

DEFAULT_DAILY_PRICE_PATH = str(DAILY_PRICE_JSON)
TIMESTAMP_FORMAT = "%Y-%m-%d"
OHLC_FIELDS: tuple[str, ...] = ("open", "high", "low", "close")
VOLUME_FIELD = "volume"
PRICE_FIELDS: tuple[str, ...] = (*OHLC_FIELDS, VOLUME_FIELD)
REQUIRED_FIELDS: tuple[str, ...] = ("timestamp", *PRICE_FIELDS)


def load_daily_price_records(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> list[dict[str, Any]]:
    """Read and validate the dataset, returning plain records in file order.

    The pandas-free entry point. Use it to check a file, or from code that has
    no business holding a DataFrame.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload does not match the expected schema.
    """
    payload = _read_daily_price_file(path)
    return _validate_daily_price_payload(payload, path)


def load_daily_price_json(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> pd.DataFrame:
    """Load the validated dataset into a timestamp-indexed DataFrame.

    Returns:
        A ``pandas.DataFrame`` indexed by ``timestamp``, sorted ascending, with
        numeric ``open``, ``high``, ``low``, ``close`` and ``volume`` columns.
    """
    return _build_daily_price_frame(load_daily_price_records(path))


def load_daily_price_timestamps(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> pd.DatetimeIndex:
    """Return the validated timestamp index."""
    return load_daily_price_json(path).index


def load_daily_price_open(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> pd.Series:
    """Return the validated ``open`` series."""
    return _load_daily_price_field(path, "open")


def load_daily_price_high(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> pd.Series:
    """Return the validated ``high`` series."""
    return _load_daily_price_field(path, "high")


def load_daily_price_low(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> pd.Series:
    """Return the validated ``low`` series."""
    return _load_daily_price_field(path, "low")


def load_daily_price_close(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> pd.Series:
    """Return the validated ``close`` series."""
    return _load_daily_price_field(path, "close")


def load_daily_price_volume(path: str | Path = DEFAULT_DAILY_PRICE_PATH) -> pd.Series:
    """Return the validated ``volume`` series."""
    return _load_daily_price_field(path, "volume")


def _load_daily_price_field(path: str | Path, field_name: str) -> pd.Series:
    return load_daily_price_json(path)[field_name]


def _read_daily_price_file(path: str | Path) -> Any:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Daily price file not found: {file_path}")

    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in {file_path}: {exc.msg} at line {exc.lineno}, column {exc.colno}."
        ) from exc


def _validate_daily_price_payload(payload: Any, path: str | Path) -> list[dict[str, Any]]:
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
        validated_row = _validate_daily_price_row(row, index)
        timestamp = validated_row["timestamp"]
        if timestamp in seen_timestamps:
            raise ValueError(f"Duplicate timestamp '{timestamp}' found at entry {index}.")
        seen_timestamps.add(timestamp)
        validated_rows.append(validated_row)

    return validated_rows


def _validate_daily_price_row(row: Any, index: int) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError(f"Entry {index} must be a JSON object, got {type(row).__name__}.")

    missing_fields = [field for field in REQUIRED_FIELDS if field not in row]
    if missing_fields:
        raise ValueError(f"Entry {index} is missing required fields: {', '.join(missing_fields)}.")

    validated_row: dict[str, Any] = {
        "timestamp": _validate_timestamp(row["timestamp"], index),
    }
    for field_name in OHLC_FIELDS:
        validated_row[field_name] = _validate_positive_number(row[field_name], field_name, index)
    validated_row[VOLUME_FIELD] = _validate_non_negative_number(
        row[VOLUME_FIELD], VOLUME_FIELD, index
    )

    return validated_row


def _validate_timestamp(value: Any, index: int) -> str:
    if not isinstance(value, str):
        raise ValueError(
            f"Entry {index} field 'timestamp' must be a string in {TIMESTAMP_FORMAT} format."
        )

    try:
        parsed = datetime.strptime(value, TIMESTAMP_FORMAT)
    except ValueError as exc:
        raise ValueError(
            f"Entry {index} field 'timestamp' must match {TIMESTAMP_FORMAT}; got {value!r}."
        ) from exc

    if parsed.strftime(TIMESTAMP_FORMAT) != value:
        raise ValueError(
            f"Entry {index} field 'timestamp' must be normalized as {TIMESTAMP_FORMAT}; "
            f"got {value!r}."
        )

    return value


def _as_finite_number(value: Any, field_name: str, index: int, requirement: str) -> float:
    """Reject anything that is not a real, finite number.

    ``json.loads`` accepts the non-standard ``NaN``, ``Infinity`` and
    ``-Infinity`` literals, so a dataset can carry them. They have to be caught
    here: a comparison against a NaN is always false, so a NaN price slips
    through any ``value <= 0`` guard untouched and reaches the models.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Entry {index} field '{field_name}' must be {requirement}, got {value!r}.")
    numeric_value = float(value)
    if not math.isfinite(numeric_value):
        raise ValueError(f"Entry {index} field '{field_name}' must be finite, got {value!r}.")
    return numeric_value


def _validate_positive_number(value: Any, field_name: str, index: int) -> float:
    numeric_value = _as_finite_number(value, field_name, index, "a finite positive number")
    if numeric_value <= 0:
        raise ValueError(
            f"Entry {index} field '{field_name}' must be greater than 0, got {value!r}."
        )
    return numeric_value


def _validate_non_negative_number(value: Any, field_name: str, index: int) -> float:
    numeric_value = _as_finite_number(
        value, field_name, index, "a finite non-negative number"
    )
    if numeric_value < 0:
        raise ValueError(
            f"Entry {index} field '{field_name}' must be greater than or equal to 0, "
            f"got {value!r}."
        )
    return numeric_value


def _build_daily_price_frame(records: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame.from_records(records)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], format=TIMESTAMP_FORMAT)
    frame = frame.sort_values("timestamp")
    frame = frame.set_index("timestamp")
    frame.index.name = "timestamp"
    return frame
