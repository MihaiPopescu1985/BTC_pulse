"""Recompute one UTC day's totals from a running node alone.

Nothing else here takes part: no crawler, no block files, no databases. For
every main-chain block whose timestamp falls on the day, every output of every
transaction is summed, each transaction is put in the value band its total falls
into, the fee and the size the node gives for it make its fee rate, and the coins
it creates and spends are counted. Those are the definitions the published
datasets use, worked out from the node's own blocks instead.

The bands come from the dataset that publishes them, so a band cannot be checked
against a different band than the one it was filed under. The median is taken
the way the fees are aggregated, for the same reason.

Which blocks belong to the day is found by searching the block times. They do
not strictly increase -- a block only has to be later than the median of the
eleven before it -- so the search gives an approximate position, and the window
around it is then widened until the blocks at both ends sit outside the day.
Without that a day could come out short, which is the one answer this must not
give quietly.

Blocks are fetched one at a time. A recent block decoded to JSON is tens of
megabytes, and a day of them at once can exhaust the machine's memory.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, NamedTuple, Sequence

from datagen import daily_tx_size, fees_database, node_rpc, validation
from datagen.block_database import DATA_ONLY, MAX_SCRIPT_BYTES

SATOSHI_PER_BTC = 100_000_000
SECONDS_PER_DAY = 86_400

# How much of the day's own blocks the node is asked for at once: a verbosity
# that includes every transaction's outputs, its size and its fee.
BLOCK_VERBOSITY = 2

# Block times may run ahead of or behind real time, so the search starts from a
# window wider than the day itself and is widened further if it has to be.
MARGIN_SECONDS = 3 * 3_600
EDGE_BLOCKS = 50
WIDEN_BY = 500
WIDENINGS = 20


class Day(NamedTuple):
    """One day as the node tells it."""

    day: str
    blocks: int
    transactions: int
    satoshi: int
    counts: list[int]
    fees: int
    median_rate: float | None
    created: int
    spent: int
    first_height: int
    last_height: int

    @property
    def btc(self) -> Decimal:
        """The day's total output value, exactly."""
        return Decimal(self.satoshi) / SATOSHI_PER_BTC

    @property
    def fees_btc(self) -> Decimal:
        """The fees the day's transactions paid, exactly."""
        return Decimal(self.fees) / SATOSHI_PER_BTC


class Window(NamedTuple):
    """The heights searched for the day's blocks, with their hashes and times."""

    first_height: int
    last_height: int
    hashes: list[str]
    times: list[int]


def verify(
    day: str, *, node: node_rpc.Node | None = None, verbose: bool = True
) -> Day:
    """Work out one UTC day's totals from the node.

    A ``node`` may be given to reuse an open connection; one opened here is
    closed again.

    Raises:
        ValueError: the day is not spelled ``YYYY-MM-DD``, or the node answered
            with an amount that is not a whole number of satoshi, or without a
            transaction's fee.
        node_rpc.RpcError: the node could not be reached or refused a call.
        RuntimeError: the day's blocks could not be bracketed.
    """
    wanted = validation.validate_day(day, where="The day to verify")
    start = day_start(wanted)
    end = start + SECONDS_PER_DAY

    connection = node if node is not None else node_rpc.Node()
    try:
        tip = connection.call("getblockcount")
        window = bracket(connection, start, end, tip)

        blocks = transactions = satoshi = fees = created = spent = 0
        rates: Counter[int] = Counter()
        counts = [0] * len(daily_tx_size.BUCKETS)
        for height, block_hash, block_time in zip(
            range(window.first_height, window.last_height + 1),
            window.hashes,
            window.times,
        ):
            if not start <= block_time < end:
                continue
            block = connection.call("getblock", block_hash, BLOCK_VERBOSITY)
            blocks += 1
            for number, transaction in enumerate(block.get("tx", ())):
                total = sum(
                    as_satoshi(
                        output.get("value"),
                        where=f"Block {height} transaction {number} output",
                    )
                    for output in transaction.get("vout", ())
                )
                satoshi += total
                transactions += 1
                counts[band_of(total)] += 1
                # The output of the genesis block can never be spent.
                if height > 0:
                    created += sum(map(is_a_coin, transaction.get("vout", ())))
                # The first one collects the reward: it spends nothing and pays no
                # fee.
                if number > 0:
                    spent += len(transaction["vin"])
                    fee = as_satoshi(
                        transaction.get("fee"),
                        where=f"Block {height} transaction {number} fee",
                    )
                    fees += fee
                    rates[rate_of(fee, transaction["vsize"])] += 1
            del block
    finally:
        if node is None:
            connection.close()

    result = Day(
        day=wanted,
        blocks=blocks,
        transactions=transactions,
        satoshi=satoshi,
        counts=counts,
        fees=fees,
        median_rate=fees_database.median(sorted(rates.items())),
        created=created,
        spent=spent,
        first_height=window.first_height,
        last_height=window.last_height,
    )
    if verbose:
        print(describe(result), flush=True)
    return result


def bracket(node: node_rpc.Node, start: int, end: int, tip: int) -> Window:
    """The heights to look through for blocks timed between ``start`` and ``end``.

    Widens until the blocks at both ends lie outside the period, so that no
    block of the day is left out of the window.

    Raises:
        RuntimeError: the ends would not come clear of the day.
    """
    first = max(0, first_at_or_after(node, start - MARGIN_SECONDS, tip) - EDGE_BLOCKS)
    last = min(tip, first_at_or_after(node, end + MARGIN_SECONDS, tip) + EDGE_BLOCKS)

    for _ in range(WIDENINGS + 1):
        heights = range(first, last + 1)
        hashes = node.batch("getblockhash", [[height] for height in heights])
        times = [
            header["time"]
            for header in node.batch("getblockheader", [[value] for value in hashes])
        ]
        below = first == 0 or times[0] < start
        above = last == tip or times[-1] >= end
        if below and above:
            return Window(
                first_height=first, last_height=last, hashes=hashes, times=times
            )
        if not below:
            first = max(0, first - WIDEN_BY)
        if not above:
            last = min(tip, last + WIDEN_BY)

    raise RuntimeError(
        f"heights {first}..{last} still begin or end inside the period after "
        f"{WIDENINGS} widenings, so the day cannot be bracketed and a total "
        f"would be short. The node's block times are not what this expects."
    )


def first_at_or_after(node: node_rpc.Node, moment: int, tip: int) -> int:
    """The lowest height whose block time is at or after ``moment``.

    Approximate by nature: block times do not strictly increase, so this finds a
    position rather than a boundary. The caller widens from it.
    """
    low, high = 0, tip
    while low < high:
        middle = (low + high) // 2
        if block_time(node, middle) < moment:
            low = middle + 1
        else:
            high = middle
    return low


def block_time(node: node_rpc.Node, height: int) -> int:
    """The timestamp in one block's header."""
    return node.call("getblockheader", node.call("getblockhash", height))["time"]


def day_start(day: str) -> int:
    """The Unix time of midnight UTC that begins ``day``."""
    midnight = datetime.strptime(day, validation.DAY_FORMAT).replace(
        tzinfo=timezone.utc
    )
    return int(midnight.timestamp())


def band_of(satoshi: int) -> int:
    """Which value band a transaction of this total belongs in."""
    for index, bucket in enumerate(daily_tx_size.BUCKETS):
        if satoshi >= bucket.lower and (bucket.upper is None or satoshi < bucket.upper):
            return index
    raise ValueError(
        f"{satoshi} satoshi falls in none of the bands {list(daily_tx_size.BUCKET_LABELS)}, "
        f"which between them have to cover every amount from zero up."
    )


def is_a_coin(output: dict[str, Any]) -> bool:
    """Whether an output can be spent, by the rule the node lists coins by."""
    script = bytes.fromhex(output["scriptPubKey"]["hex"])
    return not script.startswith(DATA_ONLY) and len(script) <= MAX_SCRIPT_BYTES


def rate_of(fee: int, virtual_bytes: int) -> int:
    """A fee as satoshi per 1000 virtual bytes, rounded the way they are stored."""
    return fees_database.rounded((2_000 * fee + virtual_bytes) // (2 * virtual_bytes))


def as_satoshi(value: Any, *, where: str) -> int:
    """An amount the node gave in BTC, as a whole number of satoshi.

    A float is refused rather than converted: a BTC amount cannot be held in one
    exactly, so accepting it here would lose the satoshi this exists to compare.
    """
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ValueError(
            f"{where} must be an exact decimal amount of BTC, got "
            f"{type(value).__name__} {value!r}."
        )
    scaled = Decimal(value) * SATOSHI_PER_BTC
    if scaled != scaled.to_integral_value():
        raise ValueError(
            f"{where} is {value} BTC, which is not a whole number of satoshi."
        )
    return int(scaled)


def describe(result: Day) -> str:
    """The day as a short report."""
    bands = ", ".join(
        f"{label}: {count}"
        for label, count in zip(daily_tx_size.BUCKET_LABELS, result.counts)
    )
    if result.median_rate is None:
        median = "none, there are only rewards"
    else:
        median = f"{result.median_rate / 1_000} sat/vB"
    return (
        f"UTC day {result.day}  (scanned heights {result.first_height}.."
        f"{result.last_height})\n"
        f"blocks: {result.blocks}   transactions: {result.transactions}\n"
        f"total outputs: {result.btc} BTC\n"
        f"fees: {result.fees_btc} BTC   median rate: {median}\n"
        f"coins created: {result.created}   spent: {result.spent}\n"
        f"transactions by value band: {bands}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Verify one day from the command line, and return the exit status."""
    parser = argparse.ArgumentParser(
        prog="python -m datagen.node_day", description=__doc__.splitlines()[0]
    )
    parser.add_argument("day", help="the UTC day to verify, as YYYY-MM-DD")
    parser.add_argument("--url", help=f"the node's RPC address (default {node_rpc.DEFAULT_URL})")
    parser.add_argument("--datadir", help="the node's data directory, to find its cookie")
    parser.add_argument("--cookie", help="the cookie file itself")
    parser.add_argument(
        "--timeout",
        type=float,
        default=node_rpc.DEFAULT_TIMEOUT,
        help=f"seconds to wait for one reply (default {node_rpc.DEFAULT_TIMEOUT})",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="no report")
    arguments = parser.parse_args(argv)

    try:
        with node_rpc.Node(
            arguments.url,
            cookie=arguments.cookie,
            datadir=arguments.datadir,
            timeout=arguments.timeout,
        ) as node:
            verify(arguments.day, node=node, verbose=not arguments.quiet)
    except (node_rpc.RpcError, OSError, RuntimeError, ValueError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
