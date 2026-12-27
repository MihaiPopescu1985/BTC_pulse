"""Keep the number of coins created and spent per day in step with the block databases.

A coin is one output that somebody can spend. A payment uses up whole coins and
makes new ones, so a day that creates more coins than it spends split them, and
a day that spends more than it creates merged them.

Not counted as created is what can never be spent, by the node's own rule: an
output that only carries data, one with a script too long to run, and the output
of the genesis block. So everything created less everything spent, up to any
day, is the number of coins that exist.

Each block database contributes its own subtotals, and a view adds them up. A
block counts only once the coins it spent are known; its database is processed
again until then.

Each database is handled in a single transaction. An interruption therefore
leaves a database either fully processed or untouched, and the next run picks up
exactly what is left.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import NamedTuple

from datagen import databases, paths, thermal_guard
from datagen.block_database import MAX_SCRIPT_BYTES

# Printed on every progress line: several aggregations walk the same databases,
# so the line has to say which of them is speaking.
AGGREGATION = "Coins"

SCHEMA = """
    CREATE TABLE IF NOT EXISTS db_days (
        db_file TEXT NOT NULL,
        date TEXT NOT NULL,
        created INTEGER NOT NULL,
        spent INTEGER NOT NULL,
        PRIMARY KEY (db_file, date)
    );
    CREATE TABLE IF NOT EXISTS db_progress (
        db_file TEXT PRIMARY KEY,
        blocks INTEGER NOT NULL
    );
    CREATE VIEW IF NOT EXISTS days AS
        SELECT date, sum(created) AS created, sum(spent) AS spent
        FROM db_days GROUP BY date ORDER BY date;
"""

# CROSS JOIN keeps SQLite to the order written: there is no index that finds the
# transactions of a block.
CREATED = f"""
    SELECT c.day, count(*)
    FROM out AS o CROSS JOIN tx AS t ON t.id = o.tx_id
    CROSS JOIN counted AS c ON c.block_id = t.block_id
    WHERE o.script IS NOT NULL AND length(o.script) <= {MAX_SCRIPT_BYTES} AND c.height > 0
    GROUP BY c.day
"""

SPENT = """
    SELECT c.day, count(*)
    FROM spent AS s CROSS JOIN tx AS t ON t.id = s.tx_id
    CROSS JOIN counted AS c ON c.block_id = t.block_id
    GROUP BY c.day
"""


class DayCoins(NamedTuple):
    """How many coins one day created and spent."""

    created: int
    spent: int


class Coins(NamedTuple):
    """The coins in one database, and how many of its blocks they come from."""

    blocks: int
    days: dict[str, DayCoins]


class Update(NamedTuple):
    """What a run did, so a caller can check rather than read the output."""

    processed: list[str]
    skipped: list[str]

    @property
    def unchanged(self) -> int:
        return len(self.skipped)


def ensure_schema() -> Path:
    """Create whatever the coins database is missing, and return its path."""
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)
    database = paths.coins_db()
    with databases.open_writable(database) as connection:
        connection.executescript(SCHEMA)
    return database


def update(
    *, pattern: str = databases.BLOCK_DATABASE_PATTERN, verbose: bool = True
) -> Update:
    """Bring the coins database up to date with the block databases.

    Args:
        pattern: which block databases to consider.
        verbose: print each database as it is handled.

    Returns:
        Which databases were processed and which were already up to date.
    """
    database = ensure_schema()
    processed: list[str] = []

    with databases.open_writable(database) as coins:
        recorded = dict(coins.execute("SELECT db_file, blocks FROM db_progress"))
        work = databases.pending(recorded, pattern=pattern)

        for number, (block_database, blocks) in enumerate(work.todo, start=1):
            thermal_guard.wait_until_cool(verbose=verbose)
            if verbose:
                print(
                    f"{AGGREGATION} {number}/{len(work.todo)}: {block_database} "
                    f"({blocks} main-chain blocks)",
                    flush=True,
                )
            _store(coins, block_database.name, daily_coins(block_database))
            processed.append(block_database.name)

    return Update(processed=processed, skipped=work.skipped)


def daily_coins(block_database: Path) -> Coins:
    """The coins created and spent per UTC day in one database's main-chain blocks."""
    with databases.open_read_only(block_database) as connection:
        blocks_by_day = databases.count_blocks_with_coins(connection, block_database.name)
        created = dict(connection.execute(CREATED))
        spent = dict(connection.execute(SPENT))
    return Coins(
        blocks=sum(blocks_by_day.values()),
        days={day: DayCoins(created.get(day, 0), spent.get(day, 0)) for day in blocks_by_day},
    )


def _store(connection: sqlite3.Connection, db_file: str, coins: Coins) -> None:
    """Replace one database's subtotals and its recorded block count, together."""
    with connection:
        connection.execute("DELETE FROM db_days WHERE db_file = ?", (db_file,))
        connection.executemany(
            "INSERT INTO db_days VALUES (?, ?, ?, ?)",
            [(db_file, day, *counts) for day, counts in coins.days.items()],
        )
        # The blocks counted rather than the blocks on the main chain: while the
        # two differ, the database is still to be done.
        connection.execute(
            "INSERT OR REPLACE INTO db_progress VALUES (?, ?)", (db_file, coins.blocks)
        )
