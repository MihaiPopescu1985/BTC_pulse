"""Keep how many addresses hold how much bitcoin, at the end of every day.

    python -m datagen.balances_database --at-once 3

What an address holds is what it was paid less what it spent, since the first
block. So a day cannot be worked out from its own blocks, as everything else
here is: it needs what every address held the day before.

**An address here is a script.** Two are the same when their scripts are. The
few old coins paid to a bare public key count too, although their script has no
address, and one key used in two kinds of address counts as two. An address is
not a person either: one person has many, and one address of an exchange holds
the bitcoin of many people.

**The work is in two steps.** First every block database is reduced to what
changed: by how much each script went up or down on each day. That is written
to a working directory, sorted by script and cut into parts, so that a script
is in the same part everywhere. Then each part is put together from all of the
databases, which fits in memory, and followed from day to day.

**What was held is kept, so the next run reads only new blocks.** It is kept as
it was some days ago, because the newest blocks can still change. The days after
that are worked out again each time.

**The day of a block never goes back.** A block states its own time, and it can
be earlier than that of the block before it. Around midnight a coin would then
be spent the day before it was made, and an address would hold less than
nothing. So a block counts on its own day or on the latest day before it on the
chain, whichever is later.

It can be stopped at any moment, and the same command goes on from there. The
databases of the first step are not read twice; the second step starts again.
Nothing may change the main chain while this runs, and the run stops if it did.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import signal
import sqlite3
import sys
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterator, NamedTuple, Sequence

import numpy

from datagen import databases, paths, thermal_guard
from datagen.block_files import MIN_FREE_BYTES
from datagen.daily_tx_size import BUCKETS
from datagen.databases import IS_A_COIN

SECONDS_PER_DAY = 86_400

# A script is known by the first 8 bytes of its hash. There have been over a
# billion, so there is a chance of a few in a hundred that two of them share
# one, and then those two are counted as one address.
SCRIPT_BYTES = 8

# The top byte of that decides the part.
PARTS = 256
PART_SHIFT = numpy.uint64(56)

CHANGE = numpy.dtype([("script", "<u8"), ("day", "<i4"), ("satoshi", "<i8")])
BALANCE = numpy.dtype([("script", "<u8"), ("satoshi", "<i8")])
OFFSET = numpy.dtype("<i8")

# This many of the newest days are worked out again by every run.
OPEN_DAYS = 2

ROWS_AT_ONCE = 100_000

SCHEMA = """
    CREATE TABLE IF NOT EXISTS days (
        date TEXT NOT NULL,
        bucket TEXT NOT NULL,
        addresses INTEGER NOT NULL,
        satoshi INTEGER NOT NULL,
        PRIMARY KEY (date, bucket)
    );
    -- One row: the block the kept balances are of, and the newest block counted.
    CREATE TABLE IF NOT EXISTS progress (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        kept_height INTEGER NOT NULL,
        kept_hash BLOB,
        counted_height INTEGER NOT NULL,
        counted_hash BLOB NOT NULL
    );
"""

CHAIN = """
    SELECT m.height, m.hash, m.db_file, b.time, b.undo
    FROM main_chain AS m JOIN block AS b ON b.hash = m.hash ORDER BY m.height
"""

# CROSS JOIN keeps SQLite to the order written: there is no index that finds the
# transactions of a block.
RECEIVED = f"""
    SELECT o.script, o.amount, c.height
    FROM out AS o CROSS JOIN tx AS t ON t.id = o.tx_id
    CROSS JOIN counted AS c ON c.block_id = t.block_id
    WHERE {IS_A_COIN} AND c.height BETWEEN :first AND :last
"""

SPENT = """
    SELECT s.script, -s.amount, c.height
    FROM spent AS s CROSS JOIN tx AS t ON t.id = s.tx_id
    CROSS JOIN counted AS c ON c.block_id = t.block_id
    WHERE c.height BETWEEN :first AND :last
"""


class Chain(NamedTuple):
    """The main chain as far as it can be counted, by height."""

    hashes: list[bytes]
    files: list[str]
    # Counted from 1970-01-01, and never going back.
    days: numpy.ndarray


class Source(NamedTuple):
    """One block database, and the blocks wanted from it."""

    database: Path
    changes: Path
    blocks: int
    first: int
    last: int


class Part(NamedTuple):
    """One part of all scripts, and where its pieces are."""

    number: int
    # Each with the first of its rows and how many there are.
    changes: list[tuple[Path, int, int]]
    kept: Path | None
    keep: Path | None


class Update(NamedTuple):
    """What a run did, so a caller can check rather than read the output."""

    processed: list[str]
    days: int


def update(*, at_once: int = 1, verbose: bool = True) -> Update:
    """Bring the balances up to date with the block databases.

    Args:
        at_once: how many block databases, or parts, to work on at the same time.
        verbose: print progress.

    Returns:
        Which databases were read, and how many days were written.

    Raises:
        RuntimeError: the main chain changed during the run or below the kept
            balances, an address held less than nothing, or the drive is full.
    """
    if at_once < 1:
        raise ValueError(f"at_once must be one or more, got {at_once}.")
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)

    state = databases.state_of_chain()
    chain = _chain()
    tip = len(chain.hashes) - 1

    with databases.open_writable(paths.balances_db()) as connection:
        connection.executescript(SCHEMA)
        progress = connection.execute(
            "SELECT kept_height, kept_hash, counted_height, counted_hash FROM progress"
        ).fetchone()
        kept, kept_hash, counted, counted_hash = progress or (-1, None, -1, None)
        if kept >= 0 and (kept >= tip or chain.hashes[kept] != kept_hash):
            raise RuntimeError(
                f"the block at height {kept}, which the balances in {paths.balances_dir()} "
                f"are of, is not on the main chain any more. Delete them and "
                f"{paths.balances_db()}, and run this again to count from the start."
            )
        if tip < 0 or (counted == tip and chain.hashes[tip] == counted_hash):
            return Update(processed=[], days=0)

        # The last block of the newest day that is old enough to keep.
        keep = int(numpy.searchsorted(chain.days, chain.days[tip] - OPEN_DAYS, "right")) - 1
        keep = max(keep, kept)

        work = paths.balances_dir() / "changes"
        work.mkdir(parents=True, exist_ok=True)
        sources = _sources(chain, kept + 1, tip, work)
        todo = [source for source in sources if not source.changes.exists()]
        for number, source in enumerate(
            _run(_reduce, [(source, chain.days) for source in todo], at_once, verbose), start=1
        ):
            _say(verbose, f"{number}/{len(todo)}: {source}")

        counts, satoshi = _follow(chain, sources, kept, keep, tip, at_once, verbose)
        if databases.state_of_chain() != state:
            raise RuntimeError(
                f"{paths.chain_db()} changed during the run, so nothing was stored. Run "
                f"this again when nothing else is updating the databases."
            )
        written = _store(connection, chain, kept, keep, tip, counts, satoshi)

    # Only now: until the line above, what these replace was still needed.
    shutil.rmtree(work)
    for directory in paths.balances_dir().iterdir():
        if directory != _kept_dir(keep):
            shutil.rmtree(directory)
    return Update(processed=[source.database.name for source in todo], days=written)


def _chain() -> Chain:
    """The main chain up to the last block before one whose spent coins are not known yet.

    Raises:
        RuntimeError: a height is missing, so every later one would be read as
            another block.
    """
    with databases.open_read_only(paths.chain_db()) as connection:
        found = connection.execute(CHAIN).fetchall()
    if [row[0] for row in found] != list(range(len(found))):
        raise RuntimeError(f"{paths.chain_db()} does not hold every height of the main chain once.")
    # The genesis block never gets undo data, and spends nothing.
    end = next((row[0] for row in found if row[0] > 0 and not row[4]), len(found))
    found = found[:end]
    days = numpy.asarray([row[3] // SECONDS_PER_DAY for row in found], dtype=numpy.int32)
    return Chain(
        hashes=[row[1] for row in found],
        files=[row[2] for row in found],
        days=numpy.maximum.accumulate(days) if found else days,
    )


def _sources(chain: Chain, first: int, last: int, work: Path) -> list[Source]:
    """The databases that hold the blocks from ``first`` to ``last``.

    What is written for a database is named after the blocks it is of, so that a
    run that goes on after a stop cannot take it for something else.
    """
    heights: dict[str, list[int]] = defaultdict(list)
    for height in range(first, last + 1):
        heights[chain.files[height]].append(height)
    sources = []
    for name, wanted in sorted(heights.items()):
        blocks = hashlib.blake2b(digest_size=16)
        for height in wanted:
            blocks.update(chain.hashes[height])
        sources.append(Source(
            database=paths.database_dir() / name,
            changes=work / f"{Path(name).stem}-{blocks.hexdigest()}",
            blocks=len(wanted), first=first, last=last,
        ))
    return sources


# --- the first step: what one block database changed ------------------------


def _reduce(source: Source, days: numpy.ndarray) -> str:
    """Write by how much each script went up or down on each day, sorted by script."""
    _require_room()
    wanted = {"first": source.first, "last": source.last}
    pieces = [numpy.empty(0, CHANGE)]
    with databases.open_read_only(source.database) as connection:
        databases.count_blocks_with_coins(connection, source.database.name)
        found, = connection.execute(
            "SELECT count(*) FROM counted WHERE height BETWEEN :first AND :last", wanted
        ).fetchone()
        if found != source.blocks:
            raise RuntimeError(
                f"{source.database} holds {found} of the {source.blocks} blocks wanted from it, "
                f"with the coins they spent."
            )
        for query in (RECEIVED, SPENT):
            cursor = connection.execute(query, wanted)
            while rows := cursor.fetchmany(ROWS_AT_ONCE):
                scripts, amounts, heights = zip(*rows)
                piece = numpy.empty(len(rows), CHANGE)
                piece["script"] = _short(scripts)
                piece["day"] = days[numpy.asarray(heights)]
                piece["satoshi"] = amounts
                pieces.append(piece)
    changes = _by_script_and_day(numpy.concatenate(pieces))
    changes = changes[changes["satoshi"] != 0]

    # Where each part begins, and where the last one ends.
    parts = (changes["script"] >> PART_SHIFT).astype(numpy.int64)
    offsets = numpy.searchsorted(parts, numpy.arange(PARTS + 1)).astype(OFFSET)
    unfinished = source.changes.with_suffix(".unfinished")
    with open(unfinished, "wb") as file:
        offsets.tofile(file)
        changes.tofile(file)
    unfinished.replace(source.changes)
    return source.database.name


def _short(scripts: Sequence[bytes]) -> numpy.ndarray:
    """What each script is known by: the start of its hash, as a number."""
    digest = hashlib.blake2b
    joined = b"".join([digest(script, digest_size=SCRIPT_BYTES).digest() for script in scripts])
    return numpy.frombuffer(joined, ">u8")


def _by_script_and_day(changes: numpy.ndarray) -> numpy.ndarray:
    """Sorted by script and then day, with one row for each pair."""
    changes = changes[numpy.lexsort((changes["day"], changes["script"]))]
    if not len(changes):
        return changes
    script, day = changes["script"], changes["day"]
    first = numpy.flatnonzero(
        numpy.concatenate(([True], (script[1:] != script[:-1]) | (day[1:] != day[:-1])))
    )
    together = changes[first]
    together["satoshi"] = numpy.add.reduceat(changes["satoshi"], first)
    return together


# --- the second step: every script from day to day --------------------------


def _follow(
    chain: Chain, sources: Sequence[Source], kept: int, keep: int, tip: int,
    at_once: int, verbose: bool,
) -> tuple[numpy.ndarray, numpy.ndarray]:
    """By how much each day changed what each band holds, and the balances to keep."""
    begins = [numpy.fromfile(source.changes, OFFSET, PARTS + 1) for source in sources]
    old = _kept_dir(kept) if kept >= 0 else None
    new = _kept_dir(keep) if keep > kept else None
    if new:
        # Left by a run that stopped before it said they were there.
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir()
    parts = [
        Part(
            number=number,
            changes=[
                (source.changes, int(begin[number]), int(begin[number + 1] - begin[number]))
                for source, begin in zip(sources, begins) if begin[number + 1] > begin[number]
            ],
            kept=old and old / f"{number:03}",
            keep=new and new / f"{number:03}",
        )
        for number in range(PARTS)
    ]
    first_day, last_day = int(chain.days[kept + 1]), int(chain.days[tip])
    keep_day = int(chain.days[keep]) if keep >= 0 else first_day - 1
    shape = (last_day - first_day + 1, len(BUCKETS))
    counts, satoshi = numpy.zeros(shape, numpy.int64), numpy.zeros(shape, numpy.int64)
    tasks = [(part, first_day, last_day, keep_day) for part in parts]
    for number, (more, worth) in enumerate(_run(_follow_part, tasks, at_once, verbose), start=1):
        counts += more
        satoshi += worth
        if number % 16 == 0:
            _say(verbose, f"balances: {number}/{PARTS} parts")
    return counts, satoshi


def _follow_part(
    part: Part, first_day: int, last_day: int, keep_day: int
) -> tuple[numpy.ndarray, numpy.ndarray]:
    """Follow the scripts of one part, and write what they held at the end of ``keep_day``."""
    before = numpy.fromfile(part.kept, BALANCE) if part.kept else numpy.empty(0, BALANCE)
    size = len(before) + sum(count for _, _, count in part.changes)
    changes = numpy.empty(size, CHANGE)
    # What was held already comes in as a change on the day before the first.
    changes["script"][:len(before)] = before["script"]
    changes["day"][:len(before)] = first_day - 1
    changes["satoshi"][:len(before)] = before["satoshi"]
    at = len(before)
    for path, start, count in part.changes:
        changes[at:at + count] = numpy.fromfile(
            path, CHANGE, count, offset=(PARTS + 1) * OFFSET.itemsize + start * CHANGE.itemsize
        )
        at += count

    rows = _by_script_and_day(changes)
    del changes
    shape = (last_day - first_day + 1, len(BUCKETS))
    counts, satoshi = numpy.zeros(shape, numpy.int64), numpy.zeros(shape, numpy.int64)
    script, day = rows["script"], rows["day"].astype(numpy.int64)
    if len(rows):
        begins = numpy.concatenate(([True], script[1:] != script[:-1]))
        running = numpy.cumsum(rows["satoshi"])
        # The sum runs on from one script to the next, so what it was before each
        # script began is taken off again.
        start = numpy.flatnonzero(begins)
        offset = numpy.concatenate(([0], running[start[1:] - 1]))
        held = running - numpy.repeat(offset, numpy.diff(numpy.append(start, len(rows))))
        if held.min() < 0:
            wrong = int(held.argmin())
            raise RuntimeError(
                f"an address held {held[wrong]} satoshi on {_date(int(day[wrong]))}. Coins "
                f"were spent that no database says were made."
            )
        earlier = numpy.where(begins, 0, numpy.concatenate(([0], held[:-1])))
        new = day >= first_day
        for amounts, sign in ((held, 1), (earlier, -1)):
            some = new & (amounts > 0)
            where = (day[some] - first_day, _band(amounts[some]))
            numpy.add.at(counts, where, sign)
            numpy.add.at(satoshi, where, sign * amounts[some])

        if part.keep:
            # The last row of each script up to that day is what it then held.
            until = day <= keep_day
            script, held = script[until], held[until]
            last = numpy.append(script[1:] != script[:-1], True) if len(script) else until[:0]
            last &= held > 0
            after = numpy.empty(int(last.sum()), BALANCE)
            after["script"], after["satoshi"] = script[last], held[last]
            after.tofile(part.keep)
    elif part.keep:
        numpy.empty(0, BALANCE).tofile(part.keep)
    return counts, satoshi


def _band(amounts: numpy.ndarray) -> numpy.ndarray:
    lowest = numpy.asarray([bucket.lower for bucket in BUCKETS])
    return numpy.searchsorted(lowest, amounts, "right") - 1


# --- what is written --------------------------------------------------------


def _store(
    connection: sqlite3.Connection, chain: Chain, kept: int, keep: int, tip: int,
    counts: numpy.ndarray, satoshi: numpy.ndarray,
) -> int:
    """Replace every day after the kept one, and say what is kept now, together."""
    first_day = int(chain.days[kept + 1])
    held = {}
    if kept >= 0:
        held = {
            bucket: (addresses, worth) for bucket, addresses, worth in connection.execute(
                "SELECT bucket, addresses, satoshi FROM days WHERE date = ?",
                (_date(int(chain.days[kept])),),
            )
        }
    before = numpy.asarray([held.get(bucket.label, (0, 0)) for bucket in BUCKETS], numpy.int64)
    counts = before[:, 0] + numpy.cumsum(counts, axis=0)
    satoshi = before[:, 1] + numpy.cumsum(satoshi, axis=0)
    # A day without a block, of which 2009 has a few, is not a day here.
    days = numpy.unique(chain.days[kept + 1:tip + 1]).tolist()
    with connection:
        connection.execute("DELETE FROM days WHERE date >= ?", (_date(first_day),))
        connection.executemany(
            "INSERT INTO days VALUES (?, ?, ?, ?)",
            [
                (_date(day), bucket.label, int(counts[day - first_day, band]),
                 int(satoshi[day - first_day, band]))
                for day in days for band, bucket in enumerate(BUCKETS)
            ],
        )
        connection.execute(
            "INSERT OR REPLACE INTO progress VALUES (1, ?, ?, ?, ?)",
            (keep, chain.hashes[keep] if keep >= 0 else None, tip, chain.hashes[tip]),
        )
    return len(days)


def _kept_dir(height: int) -> Path:
    return paths.balances_dir() / f"height-{height}"


def _date(day: int) -> str:
    return numpy.datetime64(day, "D").item().isoformat()


def _require_room() -> None:
    free = shutil.disk_usage(paths.balances_dir()).free
    if free < MIN_FREE_BYTES:
        raise RuntimeError(
            f"only {free / 10**9:.1f} GB left on the drive holding {paths.balances_dir()}, "
            f"and {MIN_FREE_BYTES / 10**9:.0f} GB are kept free. Make room and run this "
            f"again: it goes on from there."
        )


# --- running ----------------------------------------------------------------


def _run(
    function: Callable[..., Any], tasks: Sequence[tuple], at_once: int, verbose: bool
) -> Iterator[Any]:
    """Call ``function`` with each of the tasks, ``at_once`` at a time, in any order."""
    if at_once == 1:
        for task in tasks:
            thermal_guard.wait_until_cool(verbose=verbose)
            yield function(*task)
        return

    waiting = list(reversed(tasks))
    with ProcessPoolExecutor(at_once, initializer=_leave_stopping_to_the_parent) as processes:
        running = set()
        while waiting or running:
            while waiting and len(running) < at_once:
                thermal_guard.wait_until_cool(verbose=verbose)
                running.add(processes.submit(function, *waiting.pop()))
            done, running = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                yield future.result()


def _leave_stopping_to_the_parent() -> None:
    """Ctrl+C reaches every process; only the one that stores has to act on it."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _say(verbose: bool, message: str) -> None:
    if verbose:
        print(f"{datetime.now():%H:%M:%S} {message}", flush=True)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the update from the command line, and return the exit status."""
    parser = argparse.ArgumentParser(
        prog="python -m datagen.balances_database", description=__doc__.splitlines()[0]
    )
    parser.add_argument(
        "--at-once", type=int, default=1, metavar="N",
        help="work on N databases at the same time (default: 1)",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="no progress output")
    arguments = parser.parse_args(argv)
    if arguments.at_once < 1:
        parser.error("--at-once must be 1 or more")

    try:
        done = update(at_once=arguments.at_once, verbose=not arguments.quiet)
    except KeyboardInterrupt:
        print("stopped; the same command goes on from here", file=sys.stderr)
        return 130
    except (OSError, RuntimeError, sqlite3.Error) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    if not arguments.quiet:
        print(f"up to date: {len(done.processed)} databases read, {done.days} days written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
