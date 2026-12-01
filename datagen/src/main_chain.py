"""Resolve which stored blocks form the main chain, and at what height.

Every block knows only its parent, so the chain has to be derived. Heights come
from walking forward from the genesis block, the one whose parent is thirty-two
zero bytes. The main chain is then the path walked back from the highest block
to genesis; anything off that path is a stale block that lost a race.

The newest blocks are held back. A block at the tip can still be replaced when
the next few arrive, so the last ``MIN_CONFIRMATIONS`` heights are left out of
the result and join it on a later run.

A block whose parent has not been stored yet gets no height, and neither does
anything descended from it. A gap therefore truncates the chain rather than
producing a wrong one, and the blocks past it are picked up once the missing
parent arrives.

The whole rebuild is one transaction, so a failure leaves the previous answer in
place instead of none at all.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import NamedTuple

from datagen import paths

# A block this far from the tip is treated as settled. Six is the convention for
# Bitcoin, and the cost of being wrong here is counting a block that is later
# replaced.
MIN_CONFIRMATIONS = 6

GENESIS_PARENT_BYTES = 32

BLOCK_TABLE = "block"
MAIN_CHAIN_TABLE = "main_chain"


class Summary(NamedTuple):
    """What a rebuild found, for reporting and for a caller that wants to check."""

    stored: int
    counted: int
    top_height: int | None
    tip_height: int | None

    @property
    def not_counted(self) -> int:
        """Blocks stored but left out: stale, or too close to the tip."""
        return self.stored - self.counted


def rebuild(*, min_confirmations: int = MIN_CONFIRMATIONS, verbose: bool = True) -> Summary:
    """Recompute the main chain from the stored parent links.

    Raises:
        FileNotFoundError: no chain database, so nothing has been parsed yet.
        ValueError: ``min_confirmations`` is not a whole number of zero or more.
    """
    confirmations = _validate_confirmations(min_confirmations)
    chain_path = _require_chain()

    connection = sqlite3.connect(str(chain_path))
    try:
        _require_block_table(connection, chain_path)
        connection.executescript(_rebuild_script(confirmations))
        summary = _summarize(connection)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    if verbose:
        print(_describe(summary, confirmations), flush=True)
    return summary


def _rebuild_script(confirmations: int) -> str:
    """The rebuild, as one script so it runs as a single transaction.

    ``executescript`` takes no parameters, which is why the confirmation count is
    written into the text; it has already been checked to be an integer.
    """
    return f"""
        PRAGMA temp_store = MEMORY;
        BEGIN;
        DROP TABLE IF EXISTS {MAIN_CHAIN_TABLE};
        CREATE TEMP TABLE heights AS
        WITH RECURSIVE h(hash, height) AS (
            SELECT hash, 0 FROM {BLOCK_TABLE}
                WHERE prev_hash = zeroblob({GENESIS_PARENT_BYTES})
            UNION ALL
            SELECT b.hash, h.height + 1
                FROM {BLOCK_TABLE} AS b JOIN h ON b.prev_hash = h.hash
        ) SELECT * FROM h;
        CREATE TABLE {MAIN_CHAIN_TABLE} AS
        WITH RECURSIVE m(hash, height) AS (
            SELECT * FROM (SELECT hash, height FROM heights ORDER BY height DESC, hash LIMIT 1)
            UNION ALL
            SELECT b.prev_hash, m.height - 1
                FROM m JOIN {BLOCK_TABLE} AS b ON b.hash = m.hash
                WHERE m.height > 0
        )
        SELECT m.height, m.hash, b.db_file
            FROM m JOIN {BLOCK_TABLE} AS b ON b.hash = m.hash
            WHERE m.height <= (SELECT max(height) FROM heights) - {confirmations};
        CREATE UNIQUE INDEX main_chain_hash ON {MAIN_CHAIN_TABLE}(hash);
        CREATE INDEX main_chain_file ON {MAIN_CHAIN_TABLE}(db_file);
        COMMIT;
    """


def _summarize(connection: sqlite3.Connection) -> Summary:
    stored, = connection.execute(f"SELECT count(*) FROM {BLOCK_TABLE};").fetchone()
    counted, top = connection.execute(
        f"SELECT count(*), max(height) FROM {MAIN_CHAIN_TABLE};"
    ).fetchone()
    tip, = connection.execute("SELECT max(height) FROM heights;").fetchone()
    return Summary(stored=stored, counted=counted, top_height=top, tip_height=tip)


def _describe(summary: Summary, confirmations: int) -> str:
    if summary.counted == 0:
        return (
            f"Main chain: no blocks counted; {summary.stored} stored. "
            f"Nothing reaches back to the genesis block, or everything stored is "
            f"within {confirmations} confirmations of the tip."
        )
    return (
        f"Main chain: {summary.counted} blocks (height 0..{summary.top_height}, "
        f"tip {summary.tip_height}); {summary.stored} blocks stored; "
        f"{summary.not_counted} not counted (stale, or fewer than "
        f"{confirmations} confirmations)"
    )


def _validate_confirmations(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(
            f"min_confirmations must be a whole number of blocks, got {value!r}."
        )
    if value < 0:
        raise ValueError(
            f"min_confirmations must not be negative, got {value!r}. A negative "
            f"value would include blocks past the tip rather than holding any back."
        )
    return value


def _require_chain() -> Path:
    chain_path = paths.chain_db()
    if not chain_path.is_file():
        raise FileNotFoundError(
            f"no chain database at {chain_path}. Block files have to be parsed "
            f"before a chain can be resolved from them."
        )
    return chain_path


def _require_block_table(connection: sqlite3.Connection, chain_path: Path) -> None:
    found = connection.execute(
        "SELECT count(*) FROM sqlite_master WHERE type='table' AND name=?;",
        (BLOCK_TABLE,),
    ).fetchone()[0]
    if not found:
        raise FileNotFoundError(
            f"{chain_path} holds no '{BLOCK_TABLE}' table, so no blocks have been "
            f"recorded in it yet."
        )
