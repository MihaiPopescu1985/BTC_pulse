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
from typing import NamedTuple, Sequence

from datagen import databases, paths
from datagen.databases import IS_A_COIN

DATABASE = paths.coins_db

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
    WHERE {IS_A_COIN}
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


def read(block_database: Path, day_of_height: Sequence[int] = ()) -> Coins:
    """The coins created and spent per UTC day in one database's main-chain blocks.

    ``day_of_height`` is given to every aggregation; this one does not use it.
    """
    with databases.open_read_only(block_database) as connection:
        blocks_by_day = databases.count_blocks_with_coins(connection, block_database.name)
        created = dict(connection.execute(CREATED))
        spent = dict(connection.execute(SPENT))
    return Coins(
        blocks=sum(blocks_by_day.values()),
        days={day: DayCoins(created.get(day, 0), spent.get(day, 0)) for day in blocks_by_day},
    )


def store(connection: sqlite3.Connection, db_file: str, coins: Coins) -> None:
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
