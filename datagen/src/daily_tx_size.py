"""Load and validate the published daily transaction-size composition.

This is the only sanctioned way to read ``daily_tx_size.json``.

The expected payload is a JSON array whose first element is the header and whose
remaining elements are one row per UTC day: the day, then how many main-chain
transactions of that day fell into each value bucket.

    [
        ["date", "0-0.001 BTC", "0.001-0.01 BTC", ..., "1000+ BTC"],
        ["2009-01-03", 0, 0, 0, 0, 0, 0, 0, 1],
        ...
    ]

The header must match ``BUCKET_LABELS`` exactly: it is the contract, and a
changed bucket scheme has to be noticed rather than silently reinterpreted.
Counts must be non-negative whole numbers. Days must be spelled exactly
``YYYY-MM-DD``, must not repeat, and must be in ascending order, which is how
the exporter appends them.

**A row that cannot be read raises; it does not disappear.** A day dropped in
silence is invisible downstream, because nothing further along knows how many
days it should have received: the pipeline carries on with fewer and reports
success. That is how a damaged export once reached the models as 5 usable days
out of 6534 with exit code 0.

**Gaps are legitimate** -- see ``daily_amounts`` for why the first week of 2009
is missing. Ascending order is required; contiguity is not.

Validation is pandas-free, so a file can be checked without the analysis stack.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from datagen.paths import DAILY_TX_SIZE_JSON
from datagen.validation import (
    DAY_FORMAT,
    as_non_negative_count,
    read_json_file,
    validate_day,
)

DEFAULT_PATH = str(DAILY_TX_SIZE_JSON)
DATE_COLUMN = "date"
BUCKET_LABELS: tuple[str, ...] = (
    "0-0.001 BTC",
    "0.001-0.01 BTC",
    "0.01-0.1 BTC",
    "0.1-1 BTC",
    "1-10 BTC",
    "10-100 BTC",
    "100-1000 BTC",
    "1000+ BTC",
)
HEADER: tuple[str, ...] = (DATE_COLUMN, *BUCKET_LABELS)
ROW_WIDTH = len(HEADER)


def load_buckets(path: str | Path = DEFAULT_PATH) -> dict[str, list[int]]:
    """Read and validate the dataset as a day -> bucket counts mapping.

    Each value is a list of ``len(BUCKET_LABELS)`` counts, in header order. The
    pandas-free entry point.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload does not match the expected schema.
    """
    payload = read_json_file(path, what="Daily transaction size file")
    return _validate_payload(payload, path)


def load(path: str | Path = DEFAULT_PATH) -> pd.DataFrame:
    """Load the validated counts into a day-indexed DataFrame.

    Returns:
        A ``pandas.DataFrame`` indexed by ``date`` as a ``DatetimeIndex``, with
        one integer column per bucket, in ``BUCKET_LABELS`` order.
    """
    buckets = load_buckets(path)
    index = pd.to_datetime(pd.Index(list(buckets)), format=DAY_FORMAT)
    index.name = DATE_COLUMN
    frame = pd.DataFrame(list(buckets.values()), index=index, columns=list(BUCKET_LABELS))
    return frame.astype("int64")


def load_days(path: str | Path = DEFAULT_PATH) -> list[str]:
    """Return just the validated days, in file order, as ``YYYY-MM-DD`` strings."""
    return list(load_buckets(path))


def _validate_payload(payload: Any, path: str | Path) -> dict[str, list[int]]:
    if not isinstance(payload, list):
        raise ValueError(
            f"Daily transaction size payload in {path} must be a JSON array of rows, "
            f"got {type(payload).__name__}."
        )
    if not payload:
        raise ValueError(f"Daily transaction size payload in {path} is empty.")

    header = payload[0]
    if not isinstance(header, list) or tuple(header) != HEADER:
        raise ValueError(
            f"Daily transaction size payload in {path} must start with the header "
            f"{list(HEADER)}; got {header!r}."
        )
    if len(payload) == 1:
        raise ValueError(
            f"Daily transaction size payload in {path} has a header but no rows."
        )

    buckets: dict[str, list[int]] = {}
    previous_day: str | None = None
    for offset, row in enumerate(payload[1:]):
        index = offset + 1
        if not isinstance(row, list):
            raise ValueError(f"Row {index} must be a JSON array, got {type(row).__name__}.")
        if len(row) != ROW_WIDTH:
            raise ValueError(
                f"Row {index} must hold {ROW_WIDTH} values (a day and "
                f"{len(BUCKET_LABELS)} counts), got {len(row)}."
            )

        day = validate_day(row[0], where=f"Row {index}", field=DATE_COLUMN)
        if day in buckets:
            raise ValueError(f"Duplicate day '{day}' found at row {index}.")
        if previous_day is not None and day <= previous_day:
            raise ValueError(
                f"Row {index} day '{day}' does not come after the previous row's "
                f"'{previous_day}'; rows must be in ascending order."
            )
        previous_day = day

        buckets[day] = [
            as_non_negative_count(value, where=f"Row {index} bucket '{label}'")
            for label, value in zip(BUCKET_LABELS, row[1:])
        ]

    return buckets
