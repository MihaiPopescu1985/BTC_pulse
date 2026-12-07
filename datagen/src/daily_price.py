"""Load and validate the published BTC daily OHLCV dataset.

This is the only sanctioned way to read ``daily_price.json``. A hand-rolled
parser is how a contaminated dataset once passed as 5 usable values out of 6534,
with exit code 0.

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

Validation is deliberately free of pandas, so that whatever produces this
dataset can check what it is about to write with the same rules that are
enforced when it is read back. ``validate_records`` is the entry point for that,
and importing this module does not import pandas: the frame-building functions
pull it in when they are called, and nothing else here needs it.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from datagen.paths import DAILY_PRICE_JSON
from datagen.validation import (
    DAY_FORMAT,
    as_non_negative_number,
    as_positive_number,
    read_json_file,
    validate_day,
    write_json_file,
)

if TYPE_CHECKING:  # pragma: no cover - import-time typing only
    import pandas as pd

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
    return validate_records(payload, source=path)


def load(path: str | Path = DEFAULT_PATH) -> "pd.DataFrame":
    """Load the validated dataset into a timestamp-indexed DataFrame.

    Returns:
        A ``pandas.DataFrame`` indexed by ``timestamp``, sorted ascending, with
        numeric ``open``, ``high``, ``low``, ``close`` and ``volume`` columns.
    """
    return _build_frame(load_records(path))


def load_timestamps(path: str | Path = DEFAULT_PATH) -> "pd.DatetimeIndex":
    """Return the validated timestamp index."""
    return load(path).index


def load_open(path: str | Path = DEFAULT_PATH) -> "pd.Series":
    """Return the validated ``open`` series."""
    return _load_field(path, "open")


def load_high(path: str | Path = DEFAULT_PATH) -> "pd.Series":
    """Return the validated ``high`` series."""
    return _load_field(path, "high")


def load_low(path: str | Path = DEFAULT_PATH) -> "pd.Series":
    """Return the validated ``low`` series."""
    return _load_field(path, "low")


def load_close(path: str | Path = DEFAULT_PATH) -> "pd.Series":
    """Return the validated ``close`` series."""
    return _load_field(path, "close")


def load_volume(path: str | Path = DEFAULT_PATH) -> "pd.Series":
    """Return the validated ``volume`` series."""
    return _load_field(path, "volume")


def _load_field(path: str | Path, field_name: str) -> "pd.Series":
    return load(path)[field_name]


def validate_records(records: Any, *, source: object) -> list[dict[str, Any]]:
    """Check records against the dataset contract and return them normalized.

    Public so that a producer can validate a batch it has just assembled, before
    it is written, with exactly the rules applied when the file is read back.
    Numbers come back as ``float`` and the record order is preserved.

    Args:
        records: the candidate payload, which must be a non-empty list of
            records.
        source: where the records came from, named in the error messages -- a
            path for a file, or a phrase such as "the Binance API response".

    Raises:
        ValueError: the payload does not match the contract.
    """
    if not isinstance(records, list):
        raise ValueError(
            f"Daily price payload in {source} must be a JSON array of objects, "
            f"got {type(records).__name__}."
        )
    if not records:
        raise ValueError(f"Daily price payload in {source} is empty.")

    validated_rows: list[dict[str, Any]] = []
    seen_timestamps: set[str] = set()
    for index, row in enumerate(records):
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


def _build_frame(records: list[dict[str, Any]]) -> "pd.DataFrame":
    import pandas as pd

    frame = pd.DataFrame.from_records(records)
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], format=DAY_FORMAT)
    frame = frame.sort_values("timestamp")
    frame = frame.set_index("timestamp")
    frame.index.name = "timestamp"
    return frame


def update(
    path: str | Path = DEFAULT_PATH,
    *,
    symbol: str | None = None,
    session: Any = None,
) -> list[dict[str, Any]]:
    """Extend the dataset with candles published since it was last written.

    The day the dataset ends on is fetched again rather than skipped: its candle
    was still in progress when it was stored, so the stored one is replaced.
    Everything before it is kept as it is.

    A dataset that cannot be read stops the update instead of being treated as
    absent. Treating it as absent would refetch every day since 2017 without
    saying so, and leave whatever was wrong with the file unexamined.

    Returns:
        The records now in the file, or the existing ones unchanged when the
        range held no candles.
    """
    # Imported here rather than at the top because the fetch module checks what
    # it returns against this module's contract. The two genuinely need each
    # other: one at import time for the contract, one only when a fetch happens.
    from datagen import binance_candles

    existing = _existing_records(path)
    start_day = (
        max(record["timestamp"] for record in existing)
        if existing
        else binance_candles.EARLIEST_BTCUSDT_DAY
    )

    fetched = binance_candles.fetch_daily_candles(
        symbol or binance_candles.DEFAULT_SYMBOL, start_day=start_day, session=session
    )
    if not fetched:
        return existing

    first_fetched_day = fetched[0]["timestamp"]
    kept = [record for record in existing if record["timestamp"] < first_fetched_day]
    merged = sorted(kept + fetched, key=lambda record: record["timestamp"])

    validated = validate_records(merged, source="the updated dataset")
    write_json_file(path, validated)
    return validated


def _existing_records(path: str | Path) -> list[dict[str, Any]]:
    """What the dataset already holds, or nothing at all when there is no file."""
    file_path = Path(path)
    if not file_path.is_file():
        return []
    try:
        return load_records(file_path)
    except ValueError as exc:
        raise ValueError(
            f"{file_path} cannot be extended because it cannot be read: {exc} "
            f"Delete it to fetch the whole dataset again."
        ) from exc
