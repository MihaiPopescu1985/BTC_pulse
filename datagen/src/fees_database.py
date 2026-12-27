"""Keep the per-day fees database in step with the block databases.

A transaction's fee is what it spends less what it creates. The transaction
that collects the mining reward spends nothing and pays no fee, so it is left
out of everything here.

Two figures are kept for each UTC day: the fees of all its transactions added
up, and the median fee rate, each transaction counting once whatever its size.
A rate is kept in satoshi per 1000 virtual bytes, which is how the node writes
it, and rounded to three digits.

A day's blocks can be in several databases, and the median of a day cannot be
worked out from the medians of its parts. So every database contributes how
many transactions paid each rate, and the day's median is found over all of
them whenever one changes.

**A block counts only once the coins it spent are known.** Until then its fees
would read as nothing, which looks the same as a block that paid none. Such a
block is left out, and its database is processed again until it is in.

Each database is handled in a single transaction, days included. An interruption
therefore leaves a database either fully processed or untouched, and the next run
picks up exactly what is left.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from datagen import databases, paths, thermal_guard
from datagen.databases import MAIN_CHAIN_JOIN

# Printed on every progress line: several aggregations walk the same databases,
# so the line has to say which of them is speaking.
AGGREGATION = "Fees"

RATE_DIGITS = 3

# db_rates refers to its database and day by number: it has millions of rows,
# and spelling both out in each would make it several times larger.
SCHEMA = """
    CREATE TABLE IF NOT EXISTS db_days (
        id INTEGER PRIMARY KEY,
        db_file TEXT NOT NULL,
        date TEXT NOT NULL,
        satoshi INTEGER NOT NULL,
        UNIQUE (db_file, date)
    );
    CREATE INDEX IF NOT EXISTS db_days_date ON db_days(date);
    CREATE TABLE IF NOT EXISTS db_rates (
        db_day INTEGER NOT NULL REFERENCES db_days(id),
        rate INTEGER NOT NULL,
        transactions INTEGER NOT NULL,
        PRIMARY KEY (db_day, rate)
    ) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS db_progress (
        db_file TEXT PRIMARY KEY,
        blocks INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS days (
        date TEXT PRIMARY KEY,
        satoshi INTEGER NOT NULL,
        median_rate REAL
    );
"""

# The genesis block never gets undo data, and spends nothing.
COUNTED = f"""
    CREATE TEMP TABLE counted AS
    SELECT b.id AS block_id, date(b.time, 'unixepoch') AS day
    FROM block AS b {MAIN_CHAIN_JOIN}
    WHERE b.undo = 1 OR m.height = 0;
"""
COUNTED_INDEX = "CREATE UNIQUE INDEX temp.counted_block ON counted(block_id)"

# CROSS JOIN keeps SQLite to the order written: there is no index that finds the
# transactions of a block. A virtual byte is four units of weight, rounded up.
RATES = """
    SELECT day, CAST(round(fee * 1000.0 / ((weight + 3) / 4)) AS INTEGER) AS rate,
           count(*), sum(fee)
    FROM (
        SELECT c.day AS day, t.weight AS weight,
               (SELECT sum(amount) FROM spent WHERE tx_id = t.id)
               - (SELECT sum(amount) FROM out WHERE tx_id = t.id) AS fee
        FROM tx AS t CROSS JOIN counted AS c ON c.block_id = t.block_id
    )
    WHERE fee IS NOT NULL
    GROUP BY day, rate
"""

DAY_RATES = """
    SELECT r.rate, sum(r.transactions)
    FROM db_days AS d JOIN db_rates AS r ON r.db_day = d.id
    WHERE d.date = ? GROUP BY r.rate ORDER BY r.rate
"""


class DayFees(NamedTuple):
    """What one database holds of one day: the fees, and who paid which rate."""

    satoshi: int
    rates: dict[int, int]


class Fees(NamedTuple):
    """The fees in one database, and how many of its blocks they come from."""

    blocks: int
    days: dict[str, DayFees]


class Update(NamedTuple):
    """What a run did, so a caller can check rather than read the output."""

    processed: list[str]
    skipped: list[str]

    @property
    def unchanged(self) -> int:
        return len(self.skipped)


def ensure_schema() -> Path:
    """Create whatever the fees database is missing, and return its path."""
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)
    database = paths.fees_db()
    with databases.open_writable(database) as connection:
        connection.executescript(SCHEMA)
    return database


def update(
    *, pattern: str = databases.BLOCK_DATABASE_PATTERN, verbose: bool = True
) -> Update:
    """Bring the fees database up to date with the block databases.

    Args:
        pattern: which block databases to consider.
        verbose: print each database as it is handled.

    Returns:
        Which databases were processed and which were already up to date.
    """
    database = ensure_schema()
    processed: list[str] = []

    with databases.open_writable(database) as fees:
        recorded = dict(fees.execute("SELECT db_file, blocks FROM db_progress"))
        work = databases.pending(recorded, pattern=pattern)

        for number, (block_database, blocks) in enumerate(work.todo, start=1):
            thermal_guard.wait_until_cool(verbose=verbose)
            if verbose:
                print(
                    f"{AGGREGATION} {number}/{len(work.todo)}: {block_database} "
                    f"({blocks} main-chain blocks)",
                    flush=True,
                )
            _store(fees, block_database.name, daily_fees(block_database))
            processed.append(block_database.name)

    return Update(processed=processed, skipped=work.skipped)


def daily_fees(block_database: Path) -> Fees:
    """The fees paid per UTC day in one database's main-chain blocks.

    A day whose blocks hold only mining rewards is there, with no fees.
    """
    with databases.open_read_only(block_database) as connection:
        connection.execute(COUNTED, {"db_file": block_database.name})
        connection.execute(COUNTED_INDEX)
        blocks_by_day = dict(
            connection.execute("SELECT day, count(*) FROM counted GROUP BY day ORDER BY day")
        )
        satoshi: Counter[str] = Counter()
        rates: dict[str, Counter[int]] = {day: Counter() for day in blocks_by_day}
        for day, rate, transactions, fees in connection.execute(RATES):
            satoshi[day] += fees
            rates[day][rounded(rate)] += transactions
    return Fees(
        blocks=sum(blocks_by_day.values()),
        days={day: DayFees(satoshi[day], dict(rates[day])) for day in blocks_by_day},
    )


def rounded(rate: int) -> int:
    """The rate to its first three digits, a half going up: 12,345 is 12,300."""
    step = 10 ** max(0, len(str(rate)) - RATE_DIGITS)
    return (rate + step // 2) // step * step


def median(rates: list[tuple[int, int]]) -> float | None:
    """The median of ``(rate, transactions)`` pairs in order of rate.

    Halfway between the middle two when their number is even, and None when
    there are no transactions.
    """
    total = sum(transactions for _, transactions in rates)
    if total == 0:
        return None
    return (_at(rates, (total - 1) // 2) + _at(rates, total // 2)) / 2


def _at(rates: list[tuple[int, int]], position: int) -> int:
    """The rate of the transaction at ``position``, counting from 0."""
    for rate, transactions in rates:
        if position < transactions:
            return rate
        position -= transactions
    raise IndexError("position past the last transaction")


def _store(connection: sqlite3.Connection, db_file: str, fees: Fees) -> None:
    """Replace what one database contributed, and the days that touches, together."""
    with connection:
        before = connection.execute(
            "SELECT id, date FROM db_days WHERE db_file = ?", (db_file,)
        ).fetchall()
        connection.executemany("DELETE FROM db_rates WHERE db_day = ?", [(id_,) for id_, _ in before])
        connection.execute("DELETE FROM db_days WHERE db_file = ?", (db_file,))

        for day, paid in fees.days.items():
            db_day = connection.execute(
                "INSERT INTO db_days (db_file, date, satoshi) VALUES (?, ?, ?)",
                (db_file, day, paid.satoshi),
            ).lastrowid
            connection.executemany(
                "INSERT INTO db_rates VALUES (?, ?, ?)",
                [(db_day, rate, transactions) for rate, transactions in paid.rates.items()],
            )

        for day in sorted({day for _, day in before} | set(fees.days)):
            _total(connection, day)

        # The blocks counted rather than the blocks on the main chain: while the
        # two differ, the database is still to be done.
        connection.execute(
            "INSERT OR REPLACE INTO db_progress VALUES (?, ?)", (db_file, fees.blocks)
        )


def _total(connection: sqlite3.Connection, day: str) -> None:
    """Work one day out again from every database that holds part of it."""
    satoshi, = connection.execute(
        "SELECT sum(satoshi) FROM db_days WHERE date = ?", (day,)
    ).fetchone()
    if satoshi is None:
        connection.execute("DELETE FROM days WHERE date = ?", (day,))
        return
    rates = connection.execute(DAY_RATES, (day,)).fetchall()
    connection.execute(
        "INSERT OR REPLACE INTO days VALUES (?, ?, ?)", (day, satoshi, median(rates))
    )
