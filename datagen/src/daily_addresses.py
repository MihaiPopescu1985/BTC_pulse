"""Write, read and validate how many addresses hold how much bitcoin, per day.

This is the only sanctioned way to read ``daily_addresses.json``.

The expected payload is a JSON array. The first element is the header row, and
every other one is a UTC day, with what addresses held when it ended:

    [
        ["date", "addresses with 0-0.001 BTC", ..., "addresses with 1000+ BTC",
         "bitcoin in addresses with 0-0.001 BTC", ...],
        ["2013-01-01", 311223, ..., 1257, 38.5, ..., 4703567.07379575],
        ...
    ]

The bands are those of ``daily_tx_size.BUCKETS``, in that order, twice: first
how many addresses are in each, then how much bitcoin those hold together, in
BTC. An address that holds nothing is in none of them.

Days must be spelled exactly ``YYYY-MM-DD``, must not repeat, and must be in
ascending order. Gaps are legitimate: a day is there only if the chain has
blocks on it.

**The two halves of a row have to agree.** Addresses that each hold between 1
and 10 BTC hold between 1 and 10 BTC times their number together. A row where
a band breaks that has a value in the wrong place, and is refused.

**A row that cannot be read raises; it does not disappear.** A day dropped in
silence leaves no trace, because the number of days is not known ahead of time.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, NamedTuple

from datagen import paths
from datagen.daily_tx_size import BUCKET_LABELS, BUCKETS
from datagen.paths import DAILY_ADDRESSES_JSON
from datagen.validation import (
    as_non_negative_count,
    as_non_negative_number,
    read_json_file,
    validate_day,
    write_json_file,
)

DEFAULT_PATH = str(DAILY_ADDRESSES_JSON)

SATOSHI_PER_BTC = 100_000_000

ADDRESSES_COLUMNS = tuple(f"addresses with {label}" for label in BUCKET_LABELS)
BITCOIN_COLUMNS = tuple(f"bitcoin in addresses with {label}" for label in BUCKET_LABELS)
HEADER = ("date", *ADDRESSES_COLUMNS, *BITCOIN_COLUMNS)


class DayAddresses(NamedTuple):
    """The end of one day, with one value per band in ``BUCKETS`` order."""

    addresses: list[int]
    # In BTC.
    bitcoin: list[float]


def load_addresses(path: str | Path = DEFAULT_PATH) -> dict[str, DayAddresses]:
    """Read and validate the dataset as a day -> bands mapping, ordered by day.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload does not match the expected schema.
    """
    return _validate_payload(read_json_file(path, what="Daily addresses file"), path)


def publish(path: str | Path = DEFAULT_PATH) -> dict[str, DayAddresses]:
    """Write the dataset from the balances database, and return what was written.

    The rows are validated before anything is written, with the same rules
    applied when the file is read back, so a figure this module would refuse to
    load never reaches the file.
    """
    payload = [list(HEADER)] + [
        [day, *held.addresses, *held.bitcoin] for day, held in _days_from_database().items()
    ]
    validated = _validate_payload(payload, "the balances database")
    write_json_file(path, payload)
    return validated


def _days_from_database() -> dict[str, DayAddresses]:
    """What the balances database holds for each day, in day order."""
    database = paths.balances_db()
    if not database.is_file():
        raise FileNotFoundError(
            f"no balances database at {database}. The balances have to be worked "
            f"out before this dataset can be published from them."
        )

    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT date, bucket, addresses, satoshi FROM days ORDER BY date"
        ).fetchall()
    finally:
        connection.close()

    found: dict[str, dict[str, tuple[int, int]]] = {}
    for day, label, addresses, satoshi in rows:
        found.setdefault(day, {})[label] = (addresses, satoshi)
    for day, bands in found.items():
        if set(bands) != set(BUCKET_LABELS):
            raise ValueError(
                f"{database} holds the bands {sorted(bands)} for day '{day}', and "
                f"{list(BUCKET_LABELS)} are published. The bands changed since it "
                f"was built, so it has to be built again."
            )
    return {
        day: DayAddresses(
            addresses=[bands[label][0] for label in BUCKET_LABELS],
            bitcoin=[bands[label][1] / SATOSHI_PER_BTC for label in BUCKET_LABELS],
        )
        for day, bands in found.items()
    }


def _validate_payload(payload: Any, path: str | Path) -> dict[str, DayAddresses]:
    if not isinstance(payload, list):
        raise ValueError(
            f"Daily addresses payload in {path} must be a JSON array of rows, "
            f"got {type(payload).__name__}."
        )
    if not payload or payload[0] != list(HEADER):
        raise ValueError(
            f"Daily addresses payload in {path} must start with the header {list(HEADER)}."
        )
    if len(payload) == 1:
        raise ValueError(f"Daily addresses payload in {path} has a header but no rows.")

    validated: dict[str, DayAddresses] = {}
    previous_day: str | None = None
    for index, row in enumerate(payload[1:], start=1):
        where = f"Row {index}"
        if not isinstance(row, list) or len(row) != len(HEADER):
            raise ValueError(f"{where} must be an array of {len(HEADER)} values; got {row!r}.")
        day = validate_day(row[0], where=where, field="date")
        if previous_day is not None and day <= previous_day:
            raise ValueError(
                f"{where} day '{day}' does not come after the previous row's "
                f"'{previous_day}'; days must be in ascending order and not repeat."
            )
        previous_day = day

        named = list(zip(HEADER, row))[1:]
        bands = len(BUCKETS)
        held = DayAddresses(
            addresses=[
                as_non_negative_count(value, where=f"Day '{day}' {name}")
                for name, value in named[:bands]
            ],
            bitcoin=[
                as_non_negative_number(value, where=f"Day '{day}' {name}")
                for name, value in named[bands:]
            ],
        )
        _require_agreement(day, held)
        validated[day] = held

    return validated


def _require_agreement(day: str, held: DayAddresses) -> None:
    """Raise if the addresses of a band cannot hold what the band holds."""
    for bucket, addresses, bitcoin in zip(BUCKETS, held.addresses, held.bitcoin):
        satoshi = round(bitcoin * SATOSHI_PER_BTC)
        # An address that holds nothing is not counted, so the least is 1 satoshi.
        least = addresses * max(bucket.lower, 1)
        most = None if bucket.upper is None else addresses * (bucket.upper - 1)
        if satoshi < least or (most is not None and satoshi > most) or (satoshi and not addresses):
            raise ValueError(
                f"Day '{day}' has {addresses} addresses with {bucket.label} that hold "
                f"{bitcoin} BTC together, which is not possible."
            )
