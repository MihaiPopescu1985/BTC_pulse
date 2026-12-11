"""Fetch the node's main-chain block hashes, from genesis to the tip.

The node is asked for the hash at every height in turn, in batches, and the
answers are written one per line to a text file: the line number is the height.

Two properties of that file are load-bearing. It is not a database, so nothing
about it is shared with the way the chain is resolved from the parsed block
files, and an answer that agrees was reached twice over. And the line number
being the height means the file cannot be read wrongly by accident -- which is
why there is no option to start part way up: a file that began at a height
other than zero would look exactly like a complete one.

The list is fetched whole on every run rather than extended. The recent end of
the chain can be replaced, and an extended file would hold on to hashes the node
has abandoned.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import NamedTuple, Sequence

from datagen import node_rpc, paths, validation

HASH_CHARACTERS = 64
HASH_DIGITS = set("0123456789abcdef")

# Heights per round trip. Large enough that the round trip is not the cost,
# small enough that one reply is a few hundred kilobytes.
FETCH_BATCH = 2000

# How often to say where the fetch has got to. The whole chain is some hundreds
# of batches, so a line per batch would be a page of them.
PROGRESS_EVERY = 50_000


class Dump(NamedTuple):
    """What a completed dump wrote, for reporting and for a caller to check."""

    path: Path
    hashes: int
    top_height: int
    seconds: float

    @property
    def rate(self) -> float:
        """Hashes per second, over the fetch and the write together."""
        return self.hashes / self.seconds if self.seconds > 0 else 0.0


def dump(
    *,
    top_height: int | None = None,
    batch: int = FETCH_BATCH,
    path: str | Path | None = None,
    node: node_rpc.Node | None = None,
    verbose: bool = True,
) -> Dump:
    """Write every main-chain hash up to ``top_height`` to ``path``.

    ``top_height`` defaults to the node's current block count, and ``path`` to
    the configured location. A ``node`` may be given to reuse an open
    connection; one opened here is closed again.

    Raises:
        node_rpc.RpcError: the node could not be reached or refused a call.
        ValueError: ``top_height`` or ``batch`` is not a usable number.
        FileNotFoundError: the directory to write into does not exist.
    """
    size = _validated_batch(batch)
    requested = None if top_height is None else _validated_height(top_height)
    target = Path(path) if path is not None else paths.main_chain_hashes()
    if path is None:
        paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)

    connection = node if node is not None else node_rpc.Node()
    started = time.monotonic()
    try:
        top = (
            _validated_height(
                connection.call("getblockcount"), what="The node's block count"
            )
            if requested is None
            else requested
        )
        if verbose:
            print(
                f"Fetching main-chain hashes for heights 0..{top} from "
                f"{connection.url} (cookie from {connection.cookie_source})",
                flush=True,
            )
        hashes = fetch(connection, top, batch=size, verbose=verbose)
    finally:
        if node is None:
            connection.close()

    validation.replace_atomically(target, "".join(f"{value}\n" for value in hashes))
    result = Dump(
        path=target,
        hashes=len(hashes),
        top_height=top,
        seconds=time.monotonic() - started,
    )
    if verbose:
        print(
            f"Wrote {result.hashes} hashes (height 0..{result.top_height}) to "
            f"{result.path} in {result.seconds:.1f}s, {result.rate:.0f}/s",
            flush=True,
        )
    return result


def fetch(
    node: node_rpc.Node,
    top_height: int,
    *,
    batch: int = FETCH_BATCH,
    verbose: bool = True,
) -> list[str]:
    """Every main-chain hash from height 0 to ``top_height``, in height order.

    Raises:
        node_rpc.RpcError: a call failed.
        ValueError: the node answered with something that is not a block hash.
    """
    size = _validated_batch(batch)
    wanted = _validated_height(top_height) + 1
    hashes: list[str] = []
    started = time.monotonic()
    reported = 0

    while len(hashes) < wanted:
        heights = range(len(hashes), min(len(hashes) + size, wanted))
        answers = node.batch("getblockhash", [[height] for height in heights])
        hashes.extend(
            _validated_hash(answer, f"The hash of block {height}")
            for height, answer in zip(heights, answers)
        )
        if verbose and len(hashes) - reported >= PROGRESS_EVERY:
            reported = len(hashes)
            elapsed = time.monotonic() - started
            rate = len(hashes) / elapsed if elapsed > 0 else 0
            print(f"  {len(hashes)}/{wanted} hashes ({rate:.0f}/s)", flush=True)

    return hashes


def load(path: str | Path | None = None) -> list[str]:
    """The dumped hashes, the position in the list being the height.

    Raises:
        FileNotFoundError: nothing has been dumped yet.
        ValueError: a line is not a block hash, so the positions past it would
            no longer be heights.
    """
    target = Path(path) if path is not None else paths.main_chain_hashes()
    try:
        text = target.read_text()
    except FileNotFoundError:
        raise FileNotFoundError(
            f"no main-chain hash list at {target}. It has to be fetched from a "
            f"running node before anything can be checked against it."
        ) from None
    return [
        _validated_hash(line.strip(), f"Line {number} of {target}")
        for number, line in enumerate(text.splitlines(), start=1)
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the dump from the command line, and return the exit status."""
    parser = argparse.ArgumentParser(
        prog="python -m datagen.node_main_chain",
        description=__doc__.splitlines()[0],
    )
    parser.add_argument("-o", "--out", help="where to write; the configured path by default")
    parser.add_argument(
        "--top-height", type=int, help="stop here instead of at the node's block count"
    )
    parser.add_argument("--batch", type=int, default=FETCH_BATCH, help="heights per round trip")
    parser.add_argument("--url", help=f"the node's RPC address (default {node_rpc.DEFAULT_URL})")
    parser.add_argument("--datadir", help="the node's data directory, to find its cookie")
    parser.add_argument("--cookie", help="the cookie file itself")
    parser.add_argument(
        "--timeout",
        type=float,
        default=node_rpc.DEFAULT_TIMEOUT,
        help=f"seconds to wait for one reply (default {node_rpc.DEFAULT_TIMEOUT})",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="no progress output")
    arguments = parser.parse_args(argv)

    try:
        with node_rpc.Node(
            arguments.url,
            cookie=arguments.cookie,
            datadir=arguments.datadir,
            timeout=arguments.timeout,
        ) as node:
            dump(
                top_height=arguments.top_height,
                batch=arguments.batch,
                path=arguments.out,
                node=node,
                verbose=not arguments.quiet,
            )
    except (node_rpc.RpcError, OSError, ValueError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0


def _validated_hash(value: object, what: str) -> str:
    """A block hash as the node prints it: 64 hexadecimal characters."""
    if not isinstance(value, str):
        raise ValueError(f"{what} is {value!r}, which is not a hash.")
    text = value.strip().lower()
    if len(text) != HASH_CHARACTERS or not set(text) <= HASH_DIGITS:
        raise ValueError(
            f"{what} is {value!r}, which is not {HASH_CHARACTERS} hexadecimal "
            f"characters."
        )
    return text


def _validated_height(value: object, *, what: str = "top_height") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{what} must be a whole number of blocks, got {value!r}.")
    if value < 0:
        raise ValueError(
            f"{what} must not be negative, got {value!r}. Height 0 is the genesis "
            f"block, so there is nothing below it to fetch."
        )
    return value


def _validated_batch(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"batch must be a whole number of heights, got {value!r}.")
    if value < 1:
        raise ValueError(
            f"batch must ask for at least one height, got {value!r}. A batch of "
            f"none would make no progress and never finish."
        )
    return value


if __name__ == "__main__":
    sys.exit(main())
