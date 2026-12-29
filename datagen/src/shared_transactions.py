"""Give a transaction that is in more than one block to the one on the main chain.

Two miners can find a block at the same height, and the two blocks then hold
mostly the same transactions. A node that saw both keeps both, usually in one
block file. A database stores a transaction once, under the block it was first
read from, and that can be the block that lost. Everything that counts the main
chain would then leave the transaction out.

So a database also lists every block that holds such a transaction, and this
moves the transaction once the main chain says which of them counts. It has to
run after the main chain is resolved and before anything is counted.
"""
from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from datagen import databases, paths
from datagen.databases import MAIN_CHAIN_JOIN

# A block that is not on the main chain is what makes a move possible, so only
# databases with one are looked at.
WITH_A_BLOCK_OFF_THE_CHAIN = """
    SELECT DISTINCT db_file FROM block
    WHERE hash NOT IN (SELECT hash FROM main_chain) ORDER BY db_file
"""

SETTLED = f"""
    CREATE TEMP TABLE settled AS SELECT b.id AS block_id FROM block AS b {MAIN_CHAIN_JOIN}
"""

# Two main-chain blocks can hold the same reward transaction, which happened
# twice in 2010. That one is where it counts already, and stays.
TO_MOVE = """
    SELECT min(s.block_id), s.tx_id
    FROM shared AS s JOIN tx AS t ON t.id = s.tx_id
    WHERE s.block_id IN (SELECT block_id FROM settled)
      AND t.block_id NOT IN (SELECT block_id FROM settled)
    GROUP BY s.tx_id
"""


class Settled(NamedTuple):
    """How many transactions were moved, by database."""

    moved: dict[str, int]


def settle(*, verbose: bool = True) -> Settled:
    """Move every shared transaction that is under a block that does not count."""
    with databases.open_read_only(paths.chain_db()) as chain:
        names = [name for name, in chain.execute(WITH_A_BLOCK_OFF_THE_CHAIN)]
    moved = {}
    for name in names:
        database = paths.database_dir() / name
        moves = _moves(database)
        if not moves:
            continue
        with databases.open_writable(database) as connection, connection:
            connection.executemany("UPDATE tx SET block_id = ? WHERE id = ?", moves)
        moved[name] = len(moves)
        if verbose:
            print(
                f"{name}: {len(moves)} transactions moved to the block on the main chain",
                flush=True,
            )
    return Settled(moved)


def _moves(database: Path) -> list[tuple[int, int]]:
    """The block each transaction belongs to, for those that are under another."""
    with databases.open_read_only(database) as connection:
        # A database gets the list the next time its file is loaded.
        if not databases.has_table(connection, "shared"):
            return []
        connection.execute(SETTLED, {"db_file": database.name})
        return connection.execute(TO_MOVE).fetchall()
