"""Open the generated databases, and find which of them need work.

A query over one ``blk*.db`` almost always has to know which of its blocks are
on the main chain, and that answer lives in ``chain.db``. Attaching it here
means every reader gets it, and ``MAIN_CHAIN_JOIN`` can be dropped into a query
without each one arranging its own connection.

**Opened with ``immutable=1``, which promises SQLite the file will not change
while it is open.** That is what makes these queries cheap: no locking, no
journal, no checking whether anything moved underneath. It is also why a
database that is still being written must not be opened through here -- the
results would be wrong without anything saying so. These databases are written
once and then only read, which is what makes the promise safe to make.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Mapping, NamedTuple

from datagen import paths
from datagen.block_database import MAX_SCRIPT_BYTES

# Keeps a block only if it is on the main chain AND this database is the file the
# block was first stored in. That drops stale (orphan) blocks, and counts a block
# written into two blk*.dat files only once. Bind :db_file to the database's file
# name, for example "blk00012.db".
MAIN_CHAIN_JOIN = "JOIN chain.main_chain AS m ON m.hash = b.hash AND m.db_file = :db_file"

CHAIN_SCHEMA = "chain"

# The genesis block never gets undo data, and spends nothing.
COUNTED = f"""
    CREATE TEMP TABLE counted AS
    SELECT b.id AS block_id, m.height AS height, date(b.time, 'unixepoch') AS day
    FROM block AS b {MAIN_CHAIN_JOIN}
    WHERE b.undo = 1 OR m.height = 0;
"""
COUNTED_INDEX = "CREATE UNIQUE INDEX temp.counted_block ON counted(block_id)"

# An output, in a query that joins ``counted``, that is a coin somebody can
# spend. This is the node's own rule for what it lists as unspent.
IS_A_COIN = f"o.script IS NOT NULL AND length(o.script) <= {MAX_SCRIPT_BYTES} AND c.height > 0"

BLOCK_DATABASE_PATTERN = "blk*.db"

WRITABLE_MODE = 0o666
READ_ONLY_MODE = 0o444


class Pending(NamedTuple):
    """Which block databases need processing, and which are already done."""

    todo: list[tuple[Path, int]]
    skipped: list[str]


@contextmanager
def open_read_only(database: str | Path) -> Iterator[sqlite3.Connection]:
    """Open ``database`` for reading, with ``chain.db`` attached as ``chain``.

    A context manager, so the connection closes even when the query raises.

    Temporary tables are kept in memory, so a sort or a GROUP BY over millions
    of rows does not write scratch files to the drive holding the databases.

    Raises:
        FileNotFoundError: the database, or the main chain database, is absent.
            SQLite reports a missing main database as "unable to open database
            file" without saying which, so both are checked here by name.
    """
    database_path = _require_file(Path(database), what="database")
    chain_path = _require_file(paths.chain_db(), what="main chain database")

    connection = sqlite3.connect(_read_only_uri(database_path), uri=True)
    try:
        connection.execute("PRAGMA temp_store = MEMORY;")
        connection.execute(
            f"ATTACH DATABASE ? AS {CHAIN_SCHEMA};", (_read_only_uri(chain_path),)
        )
        yield connection
    finally:
        connection.close()


@contextmanager
def open_writable(database: Path) -> Iterator[sqlite3.Connection]:
    """Open an aggregated database for writing, and leave it read-only again.

    The file is kept read-only between runs, so the permission has to be lifted
    around the connection and put back afterwards -- including when the write
    raises, otherwise a failed run leaves the file writable for everything that
    comes later.
    """
    if database.is_file():
        os.chmod(database, WRITABLE_MODE)
    connection = sqlite3.connect(str(database))
    try:
        yield connection
    finally:
        connection.close()
        os.chmod(database, READ_ONLY_MODE)


def count_blocks_with_coins(connection: sqlite3.Connection, db_file: str) -> dict[str, int]:
    """Make the temporary table ``counted``, and return its blocks per UTC day.

    It holds the ``block_id``, ``height`` and ``day`` of the main-chain blocks
    whose spent coins are known. A block without them would read as one that
    spent nothing, so anything about spending joins this table, and records how
    many blocks it held as its progress: while that is less than the main-chain
    blocks of the database, ``pending`` gives the database again.
    """
    connection.execute(COUNTED, {"db_file": db_file})
    connection.execute(COUNTED_INDEX)
    return dict(connection.execute("SELECT day, count(*) FROM counted GROUP BY day ORDER BY day"))


def main_chain_block_counts() -> dict[str, int]:
    """How many main-chain blocks each block database holds."""
    chain_path = paths.chain_db()
    if not chain_path.is_file():
        raise FileNotFoundError(
            f"no chain database at {chain_path}. The main chain has to be resolved "
            f"before an aggregation can tell which blocks count."
        )
    connection = sqlite3.connect(_read_only_uri(chain_path), uri=True)
    try:
        return dict(
            connection.execute("SELECT db_file, count(*) FROM main_chain GROUP BY db_file;")
        )
    finally:
        connection.close()


def pending(
    recorded: Mapping[str, int], *, pattern: str = BLOCK_DATABASE_PATTERN
) -> Pending:
    """Split the block databases into those needing work and those already done.

    A database needs processing when the number of its blocks on the main chain
    differs from the number it was last processed at, which covers all three
    ways that number moves: new blocks arriving, blocks becoming settled enough
    to count, and blocks dropping off the main chain after a reorganisation.

    Args:
        recorded: how many main-chain blocks each database was processed at.
        pattern: which databases in the configured directory to consider.

    Returns:
        The databases to process with their current block count, and the names
        of those already up to date.
    """
    counted = main_chain_block_counts()
    todo: list[tuple[Path, int]] = []
    skipped: list[str] = []

    for database in sorted(paths.database_dir().glob(pattern)):
        blocks = counted.get(database.name, 0)
        if recorded.get(database.name) == blocks:
            skipped.append(database.name)
        else:
            todo.append((database, blocks))

    return Pending(todo=todo, skipped=skipped)


def state_of_chain() -> tuple[int, int, int] | None:
    """Something that is different once ``chain.db`` was written to."""
    try:
        state = paths.chain_db().stat()
    except FileNotFoundError:
        return None
    return state.st_ino, state.st_size, state.st_mtime_ns


def has_table(connection: sqlite3.Connection, name: str) -> bool:
    """Whether the connected database holds a table of this name."""
    return bool(
        connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?;", (name,)
        ).fetchone()
    )


def _read_only_uri(database_path: Path) -> str:
    return f"file:{database_path}?mode=ro&immutable=1"


def _require_file(database_path: Path, *, what: str) -> Path:
    if not database_path.is_file():
        raise FileNotFoundError(f"{what} not found: {database_path}")
    return database_path
