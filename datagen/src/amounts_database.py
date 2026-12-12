"""Keep the per-day output totals database in step with the block databases.

Each block database contributes the total value of the outputs created on each
UTC day by the transactions in its main-chain blocks. Those per-database
subtotals are stored separately, in ``db_days``, and a view sums them into one
figure per day.

Storing subtotals per database rather than one running total per day is what
makes the work resumable and correctable. Its old rows are replaced rather than
added to, so re-processing cannot double anything.

Each database is handled in a single transaction that removes its old rows, adds
the new ones and records the block count it was processed at. An interruption
therefore leaves a database either fully processed or untouched, and the next run
picks up exactly what is left.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import NamedTuple

from datagen import databases, paths, thermal_guard
from datagen.databases import MAIN_CHAIN_JOIN

SATOSHI_PER_BTC = 100_000_000

# What this aggregation is called while it is running. Both aggregations walk
# the same databases and print a line per database, so the line has to say
# which of them is speaking.
AGGREGATION = "Output totals"

SUBTOTALS_TABLE = "db_days"
PROGRESS_TABLE = "db_progress"
TOTALS_VIEW = "days"

SCHEMA = f"""
    CREATE TABLE IF NOT EXISTS {SUBTOTALS_TABLE} (
        db_file TEXT NOT NULL,
        date TEXT NOT NULL,
        amount INTEGER NOT NULL,
        PRIMARY KEY (db_file, date)
    );
    CREATE TABLE IF NOT EXISTS {PROGRESS_TABLE} (
        db_file TEXT PRIMARY KEY,
        main_blocks INTEGER NOT NULL
    );
    CREATE VIEW IF NOT EXISTS {TOTALS_VIEW} AS
        SELECT date, SUM(amount) / {SATOSHI_PER_BTC}.0 AS amount
        FROM {SUBTOTALS_TABLE} GROUP BY date ORDER BY date;
"""

DAILY_TOTALS_QUERY = f"""
    SELECT date(b.time, 'unixepoch') AS day, SUM(o.amount)
    FROM out AS o JOIN tx AS t ON o.tx_hash = t.hash
    JOIN block AS b ON t.block_hash = b.hash
    {MAIN_CHAIN_JOIN}
    GROUP BY day;
"""


class Update(NamedTuple):
    """What a run did, so a caller can check rather than read the output."""

    processed: list[str]
    skipped: list[str]

    @property
    def unchanged(self) -> int:
        return len(self.skipped)


def ensure_schema() -> Path:
    """Create whatever the totals database is missing, and return its path.

    Checks for the tables rather than for the file. A file that exists without
    them -- a run interrupted while creating it, or an empty file left behind --
    is otherwise never repaired, and every later run fails on a missing table
    with nothing to say why.

    Raises:
        RuntimeError: the database is in the superseded format, where ``days``
            is a table of running totals rather than a view over subtotals.
            Those totals cannot be split back up, so it has to be rebuilt.
    """
    directory = paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)
    database = paths.amounts_db()

    with databases.open_writable(database) as connection:
        if databases.has_table(connection, TOTALS_VIEW):
            raise RuntimeError(
                f"{database} is in the superseded format, where '{TOTALS_VIEW}' is a "
                f"table rather than a view over '{SUBTOTALS_TABLE}'. Delete it and "
                f"run the update again to rebuild it from the block databases."
            )
        connection.executescript(SCHEMA)
        connection.commit()

    assert database.parent == directory
    return database


def update(
    *, pattern: str = databases.BLOCK_DATABASE_PATTERN, verbose: bool = True
) -> Update:
    """Bring the totals database up to date with the block databases.

    Args:
        pattern: which block databases to consider.
        verbose: print each database as it is handled.

    Returns:
        Which databases were processed and which were already up to date.
    """
    database = ensure_schema()
    processed: list[str] = []

    with databases.open_writable(database) as totals:
        recorded = dict(
            totals.execute(f"SELECT db_file, main_blocks FROM {PROGRESS_TABLE};")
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

            _store(totals, block_database.name, daily_totals(block_database), blocks)
            processed.append(block_database.name)

    return Update(processed=processed, skipped=work.skipped)


def daily_totals(block_database: Path) -> list[tuple[str, int]]:
    """Output value created per UTC day by one database's main-chain blocks."""
    with databases.open_read_only(block_database) as connection:
        return connection.execute(
            DAILY_TOTALS_QUERY, {"db_file": block_database.name}
        ).fetchall()


def _store(
    totals: sqlite3.Connection, db_file: str, rows: list[tuple[str, int]], blocks: int
) -> None:
    """Replace one database's subtotals and its recorded block count, together."""
    with totals:
        totals.execute(f"DELETE FROM {SUBTOTALS_TABLE} WHERE db_file = ?;", (db_file,))
        totals.executemany(
            f"INSERT INTO {SUBTOTALS_TABLE} (db_file, date, amount) VALUES (?, ?, ?);",
            [(db_file, day, amount) for day, amount in rows],
        )
        totals.execute(
            f"INSERT OR REPLACE INTO {PROGRESS_TABLE} (db_file, main_blocks) VALUES (?, ?);",
            (db_file, blocks),
        )
