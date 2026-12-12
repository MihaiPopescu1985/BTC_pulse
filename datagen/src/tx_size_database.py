"""Keep the per-day transaction-count database in step with the block databases.

Each block database contributes, for each UTC day, how many of its main-chain
transactions fell into each value band. Those per-database subtotals are stored
separately, in ``db_days``, and a view sums them into one count per day and
band.

A band is stored under its label rather than in a column of its own, so the
schema does not have to change when the bands do, and a count left over from an
older set of bands can be recognised instead of being read as one of the
current bands.

Only non-zero counts are stored. Every transaction falls into exactly one band,
so a day with any transactions has at least one count, and a band with none is
the absence of a row.

Each database is handled in a single transaction that removes its old rows, adds
the new ones and records the block count it was processed at. An interruption
therefore leaves a database either fully processed or untouched, and the next run
picks up exactly what is left.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import NamedTuple

from datagen import databases, daily_tx_size, paths, thermal_guard

# What this aggregation is called while it is running. Both aggregations walk
# the same databases and print a line per database, so the line has to say
# which of them is speaking.
AGGREGATION = "Value bands"

SUBTOTALS_TABLE = "db_days"
PROGRESS_TABLE = "db_progress"
TOTALS_VIEW = "days"

SCHEMA = f"""
    CREATE TABLE IF NOT EXISTS {SUBTOTALS_TABLE} (
        db_file TEXT NOT NULL,
        date TEXT NOT NULL,
        bucket TEXT NOT NULL,
        transactions INTEGER NOT NULL,
        PRIMARY KEY (db_file, date, bucket)
    );
    CREATE TABLE IF NOT EXISTS {PROGRESS_TABLE} (
        db_file TEXT PRIMARY KEY,
        main_blocks INTEGER NOT NULL
    );
    CREATE VIEW IF NOT EXISTS {TOTALS_VIEW} AS
        SELECT date, bucket, SUM(transactions) AS transactions
        FROM {SUBTOTALS_TABLE} GROUP BY date, bucket;
"""


class Update(NamedTuple):
    """What a run did, so a caller can check rather than read the output."""

    processed: list[str]
    skipped: list[str]

    @property
    def unchanged(self) -> int:
        return len(self.skipped)


def ensure_schema() -> Path:
    """Create whatever the counts database is missing, and return its path.

    Checks for the tables rather than for the file, so a file left behind by an
    interrupted run is repaired instead of making every later run fail on a
    missing table.
    """
    directory = paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)
    database = paths.tx_size_db()

    with databases.open_writable(database) as connection:
        if databases.has_table(connection, TOTALS_VIEW):
            raise RuntimeError(
                f"{database} holds '{TOTALS_VIEW}' as a table rather than a view over "
                f"'{SUBTOTALS_TABLE}'. Delete it and run the update again to rebuild "
                f"it from the block databases."
            )
        connection.executescript(SCHEMA)
        connection.commit()

    assert database.parent == directory
    return database


def update(
    *, pattern: str = databases.BLOCK_DATABASE_PATTERN, verbose: bool = True
) -> Update:
    """Bring the counts database up to date with the block databases.

    Args:
        pattern: which block databases to consider.
        verbose: print each database as it is handled.

    Returns:
        Which databases were processed and which were already up to date.
    """
    database = ensure_schema()
    processed: list[str] = []

    with databases.open_writable(database) as counts:
        recorded = dict(
            counts.execute(f"SELECT db_file, main_blocks FROM {PROGRESS_TABLE};")
        )
        work = databases.pending(recorded, pattern=pattern)

        for number, (block_database, blocks) in enumerate(work.todo, start=1):
            thermal_guard.wait_until_cool(verbose=verbose)
            if verbose:
                print(
                    f"{AGGREGATION} {number}/{len(work.todo)}: {block_database} "
                    f"({blocks} main-chain blocks)",
                    flush=True,
                )

            _store(counts, block_database.name, daily_counts(block_database), blocks)
            processed.append(block_database.name)

    return Update(processed=processed, skipped=work.skipped)


def daily_counts(block_database: Path) -> list[tuple[str, str, int]]:
    """Transactions per UTC day and value band, for one database's main chain.

    Returns ``(day, band label, count)`` triples, leaving out the bands a day
    has no transactions in.
    """
    with databases.open_read_only(block_database) as connection:
        rows = connection.execute(
            daily_tx_size.bucket_counts_query(), {"db_file": block_database.name}
        ).fetchall()

    return [
        (day, label, count)
        for day, *counts in rows
        for label, count in zip(daily_tx_size.BUCKET_LABELS, counts)
        if count
    ]


def _store(
    counts: sqlite3.Connection, db_file: str, rows: list[tuple[str, str, int]], blocks: int
) -> None:
    """Replace one database's subtotals and its recorded block count, together."""
    with counts:
        counts.execute(f"DELETE FROM {SUBTOTALS_TABLE} WHERE db_file = ?;", (db_file,))
        counts.executemany(
            f"INSERT INTO {SUBTOTALS_TABLE} (db_file, date, bucket, transactions) "
            f"VALUES (?, ?, ?, ?);",
            [(db_file, day, bucket, count) for day, bucket, count in rows],
        )
        counts.execute(
            f"INSERT OR REPLACE INTO {PROGRESS_TABLE} (db_file, main_blocks) VALUES (?, ?);",
            (db_file, blocks),
        )
