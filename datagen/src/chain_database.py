"""Keep one record of every stored block: its parent, its file, and whether its undo data came.

The parents are what the main chain is resolved from. The undo data is what the
spent coins are read from, and the node writes it when it connects a block,
which can be after it has moved on to the next block file.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from pathlib import Path

from datagen import paths
from datagen.databases import has_table
from datagen.main_chain import BLOCK_TABLE, GENESIS_PARENT_BYTES, MAIN_CHAIN_TABLE

SCHEMA = f"""
    CREATE TABLE IF NOT EXISTS {BLOCK_TABLE} (
        hash BLOB PRIMARY KEY,
        prev_hash BLOB NOT NULL,
        time INTEGER NOT NULL,
        db_file TEXT NOT NULL,
        undo INTEGER NOT NULL
    );
    CREATE INDEX IF NOT EXISTS block_prev ON {BLOCK_TABLE}(prev_hash);
    CREATE INDEX IF NOT EXISTS block_without_undo ON {BLOCK_TABLE}(db_file) WHERE undo = 0;
"""


def record(database: Path) -> None:
    """Record the blocks of one database, and any undo data that has come since.

    A block held by two databases belongs to the first one recorded, and only
    that one can say its undo data came: the spent coins are read from there.
    """
    chain = sqlite3.connect(str(paths.chain_db()))
    try:
        chain.executescript(SCHEMA)
        chain.execute("ATTACH DATABASE ? AS source", (str(database),))
        with chain:
            # Without the WHERE, SQLite reads ON CONFLICT as a join condition.
            chain.execute(
                f"""
                INSERT INTO main.{BLOCK_TABLE} (hash, prev_hash, time, db_file, undo)
                SELECT hash, prev_hash, time, ?, undo FROM source.block WHERE true
                ON CONFLICT (hash) DO UPDATE SET undo = 1
                    WHERE excluded.undo = 1 AND db_file = excluded.db_file
                """,
                (database.name,),
            )
    finally:
        chain.close()


def awaiting_undo() -> dict[str, int]:
    """The databases to load again, and how many of their blocks lack undo data.

    A block is waited for while it is on the main chain or may still join it.
    Not waited for: the genesis block, which never gets undo data, and a stale
    block, which may never have been connected.

    Raises:
        RuntimeError: the chain database does not say which blocks have their
            undo data, so the databases beside it have another layout.
    """
    chain_path = paths.chain_db()
    if not chain_path.is_file():
        return {}
    chain = sqlite3.connect(f"file:{chain_path}?mode=ro", uri=True)
    try:
        if not has_table(chain, BLOCK_TABLE):
            return {}
        columns = {row[1] for row in chain.execute(f"PRAGMA table_info({BLOCK_TABLE})")}
        if "undo" not in columns:
            raise RuntimeError(
                f"{chain_path} has another layout, without undo data, and so do the "
                f"databases beside it. They are left as they are: set "
                f"{paths.DATABASE_DIR_VARIABLE} to a new directory."
            )
        without = chain.execute(
            f"SELECT hash, db_file FROM {BLOCK_TABLE} WHERE undo = 0 AND prev_hash <> ?",
            (bytes(GENESIS_PARENT_BYTES),),
        ).fetchall()
        settled = _settled_height(chain) if without else None
        waiting = Counter(
            db_file for hash_, db_file in without
            if settled is None or not _is_stale(chain, hash_, settled)
        )
        return dict(sorted(waiting.items()))
    finally:
        chain.close()


def _settled_height(chain: sqlite3.Connection) -> int | None:
    """The highest settled block, or None before anything has been resolved."""
    if not has_table(chain, MAIN_CHAIN_TABLE):
        return None
    return chain.execute(f"SELECT max(height) FROM {MAIN_CHAIN_TABLE}").fetchone()[0]


def _is_stale(chain: sqlite3.Connection, hash_: bytes, settled: int) -> bool:
    """Whether another block has settled at this one's height.

    The height is counted from the nearest ancestor on the main chain. Without
    one the block's place is unknown, and it is not called stale.
    """
    above = 0
    while True:
        found = chain.execute(
            f"SELECT height FROM {MAIN_CHAIN_TABLE} WHERE hash = ?", (hash_,)
        ).fetchone()
        if found:
            return above > 0 and found[0] + above <= settled
        parent = chain.execute(
            f"SELECT prev_hash FROM {BLOCK_TABLE} WHERE hash = ?", (hash_,)
        ).fetchone()
        if parent is None:
            return False
        hash_ = parent[0]
        above += 1
