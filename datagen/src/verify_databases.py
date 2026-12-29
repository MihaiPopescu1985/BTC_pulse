"""Check the databases against the rules of Bitcoin, and against the node.

    python -m datagen.verify_databases              every database, then the node
    python -m datagen.verify_databases --sample 50  compare more blocks with the node

Three checks, none of which trusts how the databases were made. Every settled
block has to obey the rules on money: no transaction creates more than it
spends, and the reward is no more than the subsidy and the fees. A sample of
blocks has to match the node field by field. And the coins created less the
coins spent have to be the coins the node lists as unspent.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path
from typing import Any, Iterator, NamedTuple, Sequence

from datagen import databases, node_rpc, paths, thermal_guard
from datagen.block_database import DATA_ONLY, MAX_SCRIPT_BYTES
from datagen.databases import MAIN_CHAIN_JOIN
from datagen.node_day import as_satoshi

FIRST_SUBSIDY = 50 * 100_000_000
HALVING_BLOCKS = 210_000

# A mining reward can be spent only this many blocks later.
MATURITY = 100

# Two rewards were each paid by two blocks with the same transaction, which is
# stored once. So one block of each pair has no reward here.
REPEATED_REWARDS = frozenset({91722, 91812, 91842, 91880})

# CROSS JOIN keeps SQLite to the order written. Left to choose, it looked for the
# transactions of each block in turn, which the databases have no index for.
SETTLED = f"""
    CREATE TEMP TABLE settled AS
    SELECT b.id AS block_id, m.height AS height, b.undo AS undo FROM block AS b {MAIN_CHAIN_JOIN};
"""
SETTLED_INDEX = "CREATE UNIQUE INDEX temp.settled_block ON settled(block_id)"

TRANSACTION_VALUES = """
    CREATE TEMP TABLE value AS
    SELECT t.block_id AS block_id, t.hash AS hash, m.height AS height,
           (SELECT sum(amount) FROM out WHERE tx_id = t.id) AS created,
           (SELECT sum(amount) FROM spent WHERE tx_id = t.id) AS spent
    FROM tx AS t CROSS JOIN settled AS m ON m.block_id = t.block_id
"""

BLOCK_VALUES = """
    SELECT m.height, count(v.block_id) - count(v.spent),
           ifnull(sum(CASE WHEN v.spent IS NULL THEN v.created END), 0),
           ifnull(sum(v.spent - v.created), 0)
    FROM settled AS m LEFT JOIN value AS v ON v.block_id = m.block_id GROUP BY m.block_id
"""

# A coin made and spent in the same file is in it twice: as the output, from the
# block, and as the coin, from the undo data.
COINS = f"""
    SELECT count(*), ifnull(sum(s.amount), 0),
           ifnull(sum(s.height > m.height OR (s.coinbase AND s.height + {MATURITY} > m.height)), 0),
           count(o.tx_id),
           ifnull(sum(o.tx_id IS NOT NULL AND (o.amount <> s.amount OR o.script IS NOT s.script)), 0)
    FROM spent AS s CROSS JOIN tx AS t ON t.id = s.tx_id
    CROSS JOIN settled AS m ON m.block_id = t.block_id
    LEFT JOIN tx AS made ON made.hash = s.prev_tx_hash
    LEFT JOIN out AS o ON o.tx_id = made.id AND o.position = s.prev_position
"""

# What the node counts as a coin: not an output that only carries data, one with
# a script too long to run, or the output of the genesis block.
SPENDABLE = f"""
    SELECT count(*), ifnull(sum(o.amount), 0)
    FROM out AS o CROSS JOIN tx AS t ON t.id = o.tx_id
    CROSS JOIN settled AS m ON m.block_id = t.block_id
    WHERE o.script IS NOT NULL AND length(o.script) <= {MAX_SCRIPT_BYTES} AND m.height > 0
"""


# The node reads its whole list of unspent coins for one answer, which takes minutes.
NODE_TIMEOUT = 3600


class Coins(NamedTuple):
    """A number of coins, and what they are worth in satoshi."""

    count: int
    satoshi: int


class Checked(NamedTuple):
    """What one database holds on the main chain, and what is wrong with it."""

    blocks: int
    spendable: Coins
    spent: Coins
    seen_twice: int
    problems: list[str]


def subsidy(height: int) -> int:
    """The new satoshi a block at this height may create."""
    return FIRST_SUBSIDY >> (height // HALVING_BLOCKS)


def check(database: Path) -> Checked:
    """Hold the main-chain blocks of one database to the rules on money."""
    problems: list[str] = []
    with databases.open_read_only(database) as connection:
        connection.execute(SETTLED, {"db_file": database.name})
        connection.execute(SETTLED_INDEX)
        without_undo = connection.execute(
            "SELECT height FROM settled WHERE undo = 0 AND height > 0"
        ).fetchall()
        problems += [f"block {height} has no undo data" for height, in without_undo]

        connection.execute(TRANSACTION_VALUES)
        problems += [
            f"transaction {hash_.hex()} in block {height} spends {spent} and creates {created}"
            for hash_, height, spent, created in connection.execute(
                "SELECT hash, height, spent, created FROM value WHERE created > spent OR created IS NULL"
            )
        ]
        blocks = 0
        for height, rewards, reward, fees in connection.execute(BLOCK_VALUES):
            blocks += 1
            if rewards != 1 and not (rewards == 0 and height in REPEATED_REWARDS):
                problems.append(f"block {height} has {rewards} transactions that spend nothing, not 1")
            if reward > subsidy(height) + fees:
                problems.append(
                    f"block {height} takes {reward}, more than {subsidy(height)} and {fees} in fees"
                )
        spent, spent_satoshi, too_early, twice, different = connection.execute(COINS).fetchone()
        if too_early:
            problems.append(f"{too_early} coins are spent before they could be")
        if different:
            problems.append(f"{different} of {twice} coins differ from the output they were")
        spendable = Coins(*connection.execute(SPENDABLE).fetchone())
    return Checked(blocks, spendable, Coins(spent, spent_satoshi), twice, problems)


def check_all(found: Sequence[Path], *, at_once: int = 1) -> Iterator[tuple[Path, Checked]]:
    """Check the databases, ``at_once`` at a time, in whatever order they finish."""
    waiting = list(reversed(found))
    with ProcessPoolExecutor(at_once) as processes:
        running = {}
        while waiting or running:
            while waiting and len(running) < at_once:
                thermal_guard.wait_until_cool(verbose=False)
                database = waiting.pop()
                running[processes.submit(check, database)] = database
            for future in wait(running, return_when=FIRST_COMPLETED).done:
                yield running.pop(future), future.result()


# --- against the node -------------------------------------------------------


def settled_blocks() -> list[tuple[int, str, str]]:
    """The height, hash and database of every block on the main chain."""
    with databases.open_read_only(paths.chain_db()) as connection:
        return [
            (height, hash_.hex(), db_file) for height, hash_, db_file in connection.execute(
                "SELECT height, hash, db_file FROM main_chain ORDER BY height"
            )
        ]


def stored_block(database: Path, block_hash: str) -> dict[str, Any]:
    """Everything a database holds about one block, its transactions ordered by hash.

    Not in the order of the block, which a database does not keep for the
    transactions this block shares with another.
    """
    with databases.open_read_only(database) as connection:
        number, *header = connection.execute(
            "SELECT id, hex(prev_hash), time, bits, size, hex(coinbase) FROM block WHERE hash = ?",
            (bytes.fromhex(block_hash),),
        ).fetchone()
        transactions = []
        for tx_id, *fields in connection.execute(
            "SELECT id, hex(hash), size, weight FROM tx WHERE block_id = ? ORDER BY hash", (number,)
        ).fetchall():
            transactions.append((
                tuple(fields),
                connection.execute(
                    "SELECT position, amount, hex(script), script IS NULL "
                    "FROM out WHERE tx_id = ? ORDER BY position", (tx_id,)
                ).fetchall(),
                connection.execute(
                    "SELECT position, hex(prev_tx_hash), prev_position, amount, hex(script), "
                    "height, coinbase FROM spent WHERE tx_id = ? ORDER BY position", (tx_id,)
                ).fetchall(),
            ))
    return {"header": tuple(header), "transactions": transactions}


def node_block(node: node_rpc.Node, block_hash: str) -> dict[str, Any]:
    """The same description of a block, from the node."""
    block = node.call("getblock", block_hash, 3)
    transactions = []
    for tx in block["tx"]:
        outputs, spent = [], []
        for output in tx["vout"]:
            script = output["scriptPubKey"]["hex"].upper()
            data_only = script.startswith(DATA_ONLY.hex().upper())
            outputs.append((
                output["n"], as_satoshi(output["value"], where=f"An output of {tx['txid']}"),
                "" if data_only else script, int(data_only),
            ))
        for position, source in enumerate(tx["vin"]):
            if "coinbase" in source:
                continue
            coin = source["prevout"]
            spent.append((
                position, source["txid"].upper(), source["vout"],
                as_satoshi(coin["value"], where=f"A coin spent by {tx['txid']}"),
                coin["scriptPubKey"]["hex"].upper(), coin["height"], int(coin["generated"]),
            ))
        transactions.append(((tx["txid"].upper(), tx["size"], tx["weight"]), outputs, spent))
    header = (
        block.get("previousblockhash", "0" * 64).upper(), block["time"], int(block["bits"], 16),
        block["size"], block["tx"][0]["vin"][0]["coinbase"].upper(),
    )
    return {"header": header, "transactions": sorted(transactions)}


def difference(stored: dict[str, Any], answered: dict[str, Any]) -> str | None:
    """The first thing two descriptions of a block disagree on, or None."""
    if stored["header"] != answered["header"]:
        return f"header: {stored['header']} here, {answered['header']} at the node"
    ours, theirs = stored["transactions"], answered["transactions"]
    if len(ours) != len(theirs):
        return f"{len(ours)} transactions here, {len(theirs)} at the node"
    for mine, other in zip(ours, theirs):
        for what, here, there in zip(("transaction", "outputs", "spent coins"), mine, other):
            if here != there:
                return f"{what} of {other[0][0]}: {here} here, {there} at the node"
    return None


def evenly(blocks: Sequence[Any], count: int) -> list[Any]:
    """``count`` of the blocks, spread over all of them, the first and last included."""
    if count >= len(blocks):
        return list(blocks)
    if count < 2:
        return list(blocks[:count])
    return [blocks[index * (len(blocks) - 1) // (count - 1)] for index in range(count)]


def unspent_at(node: node_rpc.Node, height: int) -> Coins:
    """The coins that were unspent after the block at ``height``.

    The node only knows its list as it is now, so what the blocks after
    ``height`` did to it is taken back.
    """
    now = node.call("gettxoutsetinfo", "none")
    count = now["txouts"]
    satoshi = as_satoshi(now["total_amount"], where="The node's total")
    for later in range(height + 1, now["height"] + 1):
        for _, outputs, spent in node_block(node, node.call("getblockhash", later))["transactions"]:
            kept = [out for out in outputs if not out[3] and len(out[2]) <= 2 * MAX_SCRIPT_BYTES]
            count -= len(kept) - len(spent)
            satoshi -= sum(out[1] for out in kept) - sum(coin[3] for coin in spent)
    return Coins(count, satoshi)


def main(argv: Sequence[str] | None = None) -> int:
    """Run every check, and return 0 only when nothing is wrong."""
    parser = argparse.ArgumentParser(
        prog="python -m datagen.verify_databases", description=__doc__.splitlines()[0]
    )
    parser.add_argument("--at-once", type=int, default=1, metavar="N", help="databases checked together")
    parser.add_argument("--sample", type=int, default=20, metavar="N", help="blocks compared with the node")
    parser.add_argument("--datadir", help="the node's data directory, to find its cookie")
    arguments = parser.parse_args(argv)

    found = sorted(paths.database_dir().glob(databases.BLOCK_DATABASE_PATTERN))
    wrong = blocks = count = satoshi = 0
    for number, (database, checked) in enumerate(check_all(found, at_once=arguments.at_once), start=1):
        print(f"{number}/{len(found)} {database.name}: {checked.blocks} blocks, "
              f"{checked.spent.count} coins spent", flush=True)
        for problem in checked.problems:
            print(f"  WRONG: {problem}", flush=True)
        wrong += len(checked.problems)
        blocks += checked.blocks
        count += checked.spendable.count - checked.spent.count
        satoshi += checked.spendable.satoshi - checked.spent.satoshi

    settled = settled_blocks()
    if blocks != len(settled):
        print(f"WRONG: {blocks} blocks checked, {len(settled)} on the main chain")
        wrong += 1
    with node_rpc.Node(datadir=arguments.datadir, timeout=NODE_TIMEOUT) as node:
        wrong += compare_with_node(node, settled, Coins(count, satoshi), sample=arguments.sample)
    print("everything agrees" if not wrong else f"{wrong} things are wrong")
    return 1 if wrong else 0


def compare_with_node(
    node: node_rpc.Node, settled: Sequence[tuple[int, str, str]], unspent: Coins, *, sample: int
) -> int:
    """Compare a sample of blocks and the unspent coins, and count what is wrong."""
    wrong = 0
    for height, block_hash, db_file in evenly(settled, sample):
        problem = difference(
            stored_block(paths.database_dir() / db_file, block_hash), node_block(node, block_hash)
        )
        print(f"block {height}: {problem or 'as the node has it'}", flush=True)
        wrong += problem is not None
    expected = unspent_at(node, settled[-1][0])
    print(f"unspent after block {settled[-1][0]}: {unspent} here, {expected} at the node", flush=True)
    return wrong + (unspent != expected)


if __name__ == "__main__":
    sys.exit(main())
