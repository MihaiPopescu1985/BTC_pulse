"""Write, read and validate the daily transaction-size composition.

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
silence leaves no trace, because the number of days is not known ahead of time:
a short dataset cannot be told apart from a short history. That is how a damaged
export once passed as 5 usable days out of 6534, with exit code 0.

**Gaps are legitimate** -- see ``daily_amounts`` for why the first week of 2009
is missing. Ascending order is required; contiguity is not.

Validation is pandas-free, so a file can be checked without the analysis stack.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from datagen import paths
from datagen.databases import MAIN_CHAIN_JOIN
from datagen.paths import DAILY_TX_SIZE_JSON
from datagen.validation import (
    DAY_FORMAT,
    as_non_negative_count,
    read_json_file,
    validate_day,
    write_json_file,
)

if TYPE_CHECKING:  # pragma: no cover - import-time typing only
    import pandas as pd

DEFAULT_PATH = str(DAILY_TX_SIZE_JSON)
DATE_COLUMN = "date"


class Bucket(NamedTuple):
    """One value band. Bounds are in satoshi: lower included, upper excluded."""

    label: str
    lower: int
    upper: int | None


# The label and the band it stands for, in one place, because the two have to
# agree: the label is what the published file is keyed by and the band is what
# produced the number under it.
BUCKETS: tuple[Bucket, ...] = (
    Bucket("0-0.001 BTC", 0, 100_000),
    Bucket("0.001-0.01 BTC", 100_000, 1_000_000),
    Bucket("0.01-0.1 BTC", 1_000_000, 10_000_000),
    Bucket("0.1-1 BTC", 10_000_000, 100_000_000),
    Bucket("1-10 BTC", 100_000_000, 1_000_000_000),
    Bucket("10-100 BTC", 1_000_000_000, 10_000_000_000),
    Bucket("100-1000 BTC", 10_000_000_000, 100_000_000_000),
    Bucket("1000+ BTC", 100_000_000_000, None),
)

BUCKET_LABELS: tuple[str, ...] = tuple(bucket.label for bucket in BUCKETS)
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


def load(path: str | Path = DEFAULT_PATH) -> "pd.DataFrame":
    """Load the validated counts into a day-indexed DataFrame.

    Returns:
        A ``pandas.DataFrame`` indexed by ``date`` as a ``DatetimeIndex``, with
        one integer column per bucket, in ``BUCKET_LABELS`` order.
    """
    import pandas as pd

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


def bucket_counts_query() -> str:
    """SQL counting a block database's transactions per day and value band.

    Each transaction is counted once, under the band its total output value
    falls into, on the UTC day of the block holding it. Only transactions in
    blocks on the main chain are counted, which is what the bound ``db_file``
    decides, so the query needs a connection with the chain attached.

    Returns one row per day: the day, then one count per band in ``BUCKETS``
    order.
    """
    bands = ",\n               ".join(
        f"SUM(CASE WHEN total_amount >= {bucket.lower} THEN 1 ELSE 0 END) "
        f"AS bucket_{index}"
        if bucket.upper is None
        else f"SUM(CASE WHEN total_amount >= {bucket.lower} "
             f"AND total_amount < {bucket.upper} THEN 1 ELSE 0 END) AS bucket_{index}"
        for index, bucket in enumerate(BUCKETS)
    )
    return f"""
        WITH tx_totals AS (
            SELECT t.hash AS tx_hash,
                   SUM(o.amount) AS total_amount,
                   b.time AS block_time
            FROM tx AS t
            JOIN out AS o ON o.tx_hash = t.hash
            JOIN block AS b ON t.block_hash = b.hash
            {MAIN_CHAIN_JOIN}
            GROUP BY t.hash
        )
        SELECT date(block_time, 'unixepoch') AS day,
               {bands}
        FROM tx_totals
        GROUP BY day
        ORDER BY day;
    """


def publish(path: str | Path = DEFAULT_PATH) -> dict[str, list[int]]:
    """Write the dataset from the aggregated counts, and return what was written."""
    return write(counts_from_database(), path)


def write(
    counts: dict[str, list[int]], path: str | Path = DEFAULT_PATH
) -> dict[str, list[int]]:
    """Write per-day band counts as the dataset, and return what was written.

    The counts are validated before anything is written, with the same rules
    applied when the file is read back, so a row this module would refuse to
    load never reaches the file. Whatever worked the counts out goes through
    here, so there is one definition of a well-formed file rather than one per
    way of producing it.
    """
    payload = [list(HEADER)] + [[day, *values] for day, values in counts.items()]
    validated = _validate_payload(payload, "the counts given")
    write_json_file(path, payload)
    return validated


def counts_from_database() -> dict[str, list[int]]:
    """Read the per-day band counts the aggregation keeps, ordered by day.

    Each value holds one count per band, in ``BUCKET_LABELS`` order, with the
    bands the aggregation stored nothing for counted as zero.

    Raises:
        FileNotFoundError: the counts database does not exist.
        ValueError: the aggregation holds a band this dataset does not publish.
    """
    from datagen import tx_size_database

    database = paths.tx_size_db()
    if not database.is_file():
        raise FileNotFoundError(
            f"no counts database at {database}. The block databases have to be "
            f"aggregated before this dataset can be published from them."
        )

    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            f"SELECT date, bucket, transactions FROM {tx_size_database.TOTALS_VIEW};"
        ).fetchall()
    finally:
        connection.close()

    position = {label: index for index, label in enumerate(BUCKET_LABELS)}
    counts: dict[str, list[int]] = {}
    for day, label, transactions in rows:
        if label not in position:
            raise ValueError(
                f"{database} holds a count for day '{day}' under band '{label}', which "
                f"is not one of the published bands {list(BUCKET_LABELS)}. The bands "
                f"changed since it was built, so it has to be rebuilt."
            )
        counts.setdefault(day, [0] * len(BUCKET_LABELS))[position[label]] = transactions

    return {day: counts[day] for day in sorted(counts)}
