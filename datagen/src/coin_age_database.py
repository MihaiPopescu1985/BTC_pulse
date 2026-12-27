"""Keep how much bitcoin each day spent, by the day it was created, in step with the block databases.

A coin is created when it is paid to somebody, and ends when it is spent. So the
time between the two is how long that bitcoin did not move, and a payment to
oneself starts it again like any other.

Two things are kept for each UTC day, both in satoshi. One is the value of the
coins it spent, separately for every day those coins were created on. The other
is the value of the coins it created. What a day created, less what has been
spent of it since, is what still has not moved from that day.

Nothing here is grouped by age. Groups are chosen when the data is read, so
changing them does not mean reading every block database again.

**A coin can be spent on a day before the one it was created on.** A block
states its own time, and one block can state an earlier time than the block
before it. Around midnight that puts the two on the wrong sides of it. These
are kept as the blocks state them.

A block counts only once the coins it spent are known; its database is processed
again until then. Each database is handled in a single transaction. An
interruption therefore leaves a database either fully processed or untouched,
and the next run picks up exactly what is left.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from pathlib import Path
from typing import NamedTuple, Sequence

from datagen import databases, paths, thermal_guard
from datagen.databases import IS_A_COIN

# Printed on every progress line: several aggregations walk the same databases,
# so the line has to say which of them is speaking.
AGGREGATION = "Coin age"

SECONDS_PER_DAY = 86_400

# db_spent has millions of rows, so it holds numbers only: its database and day
# as a row of db_days, and the day of creation counted from 1970-01-01. The view
# spells all of it out.
SCHEMA = f"""
    CREATE TABLE IF NOT EXISTS db_days (
        id INTEGER PRIMARY KEY,
        db_file TEXT NOT NULL,
        date TEXT NOT NULL,
        created INTEGER NOT NULL,
        UNIQUE (db_file, date)
    );
    CREATE INDEX IF NOT EXISTS db_days_date ON db_days(date);
    CREATE TABLE IF NOT EXISTS db_spent (
        db_day INTEGER NOT NULL REFERENCES db_days(id),
        created_day INTEGER NOT NULL,
        satoshi INTEGER NOT NULL,
        PRIMARY KEY (db_day, created_day)
    ) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS db_progress (
        db_file TEXT PRIMARY KEY,
        blocks INTEGER NOT NULL
    );
    CREATE VIEW IF NOT EXISTS created AS
        SELECT date, sum(created) AS satoshi FROM db_days GROUP BY date;
    CREATE VIEW IF NOT EXISTS spent AS
        SELECT d.date AS date,
               date(s.created_day * {SECONDS_PER_DAY}, 'unixepoch') AS created_date,
               sum(s.satoshi) AS satoshi
        FROM db_days AS d JOIN db_spent AS s ON s.db_day = d.id
        GROUP BY d.date, s.created_day;
"""

# CROSS JOIN keeps SQLite to the order written: there is no index that finds the
# transactions of a block.
CREATED = f"""
    SELECT c.day, sum(o.amount)
    FROM out AS o CROSS JOIN tx AS t ON t.id = o.tx_id
    CROSS JOIN counted AS c ON c.block_id = t.block_id
    WHERE {IS_A_COIN}
    GROUP BY c.day
"""

SPENT = """
    SELECT c.day, s.height, sum(s.amount)
    FROM spent AS s CROSS JOIN tx AS t ON t.id = s.tx_id
    CROSS JOIN counted AS c ON c.block_id = t.block_id
    GROUP BY c.day, s.height
"""

DAY_OF_HEIGHT = f"""
    SELECT m.height, b.time / {SECONDS_PER_DAY}
    FROM main_chain AS m JOIN block AS b ON b.hash = m.hash ORDER BY m.height
"""


class DayValue(NamedTuple):
    """The satoshi one day created, and spent by the day of their creation."""

    created: int
    spent: dict[int, int]


class CoinAge(NamedTuple):
    """The days in one database, and how many of its blocks they come from."""

    blocks: int
    days: dict[str, DayValue]


class Update(NamedTuple):
    """What a run did, so a caller can check rather than read the output."""

    processed: list[str]
    skipped: list[str]

    @property
    def unchanged(self) -> int:
        return len(self.skipped)


def ensure_schema() -> Path:
    """Create whatever the coin age database is missing, and return its path."""
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)
    database = paths.coin_age_db()
    with databases.open_writable(database) as connection:
        connection.executescript(SCHEMA)
    return database


def update(
    *, pattern: str = databases.BLOCK_DATABASE_PATTERN, verbose: bool = True
) -> Update:
    """Bring the coin age database up to date with the block databases.

    Args:
        pattern: which block databases to consider.
        verbose: print each database as it is handled.

    Returns:
        Which databases were processed and which were already up to date.
    """
    database = ensure_schema()
    processed: list[str] = []

    with databases.open_writable(database) as ages:
        recorded = dict(ages.execute("SELECT db_file, blocks FROM db_progress"))
        work = databases.pending(recorded, pattern=pattern)
        # The same for every database, and a second's work, so it is read once.
        days = day_of_height() if work.todo else []

        for number, (block_database, blocks) in enumerate(work.todo, start=1):
            thermal_guard.wait_until_cool(verbose=verbose)
            if verbose:
                print(
                    f"{AGGREGATION} {number}/{len(work.todo)}: {block_database} "
                    f"({blocks} main-chain blocks)",
                    flush=True,
                )
            _store(ages, block_database.name, daily_values(block_database, days))
            processed.append(block_database.name)

    return Update(processed=processed, skipped=work.skipped)


def day_of_height() -> list[int]:
    """The UTC day of every main-chain block, counted from 1970-01-01, by height.

    Raises:
        RuntimeError: a height is missing, so every later one would be read as
            the day of another block.
    """
    with databases.open_read_only(paths.chain_db()) as connection:
        found = connection.execute(DAY_OF_HEIGHT).fetchall()
    if [height for height, _ in found] != list(range(len(found))):
        raise RuntimeError(f"{paths.chain_db()} does not hold every height of the main chain once.")
    return [day for _, day in found]


def daily_values(block_database: Path, days: Sequence[int]) -> CoinAge:
    """What the main-chain blocks of one database created and spent, per UTC day.

    Args:
        block_database: the database to read.
        days: the day of each main-chain block, from ``day_of_height``.
    """
    with databases.open_read_only(block_database) as connection:
        blocks_by_day = databases.count_blocks_with_coins(connection, block_database.name)
        created = dict(connection.execute(CREATED))
        spent: dict[str, Counter[int]] = {day: Counter() for day in blocks_by_day}
        for day, height, satoshi in connection.execute(SPENT):
            spent[day][days[height]] += satoshi
    return CoinAge(
        blocks=sum(blocks_by_day.values()),
        days={day: DayValue(created.get(day, 0), dict(spent[day])) for day in blocks_by_day},
    )


def _store(connection: sqlite3.Connection, db_file: str, ages: CoinAge) -> None:
    """Replace what one database contributed and its recorded block count, together."""
    with connection:
        connection.execute(
            "DELETE FROM db_spent WHERE db_day IN (SELECT id FROM db_days WHERE db_file = ?)",
            (db_file,),
        )
        connection.execute("DELETE FROM db_days WHERE db_file = ?", (db_file,))
        for day, value in ages.days.items():
            db_day = connection.execute(
                "INSERT INTO db_days (db_file, date, created) VALUES (?, ?, ?)",
                (db_file, day, value.created),
            ).lastrowid
            connection.executemany(
                "INSERT INTO db_spent VALUES (?, ?, ?)",
                [(db_day, created_day, satoshi) for created_day, satoshi in value.spent.items()],
            )
        # The blocks counted rather than the blocks on the main chain: while the
        # two differ, the database is still to be done.
        connection.execute(
            "INSERT OR REPLACE INTO db_progress VALUES (?, ?)", (db_file, ages.blocks)
        )
