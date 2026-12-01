"""Open a generated database for reading, with the main chain attached.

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

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from datagen import paths

# Keeps a block only if it is on the main chain AND this database is the file the
# block was first stored in. That drops stale (orphan) blocks, and counts a block
# written into two blk*.dat files only once. Bind :db_file to the database's file
# name, for example "blk00012.db".
MAIN_CHAIN_JOIN = "JOIN chain.main_chain AS m ON m.hash = b.hash AND m.db_file = :db_file"

CHAIN_SCHEMA = "chain"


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


def _read_only_uri(database_path: Path) -> str:
    return f"file:{database_path}?mode=ro&immutable=1"


def _require_file(database_path: Path, *, what: str) -> Path:
    if not database_path.is_file():
        raise FileNotFoundError(f"{what} not found: {database_path}")
    return database_path
