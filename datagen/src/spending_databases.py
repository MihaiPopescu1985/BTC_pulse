"""Bring the databases made from spent coins up to date, all of them together.

    python -m datagen.spending_databases --at-once 3

These are the fees, the coins created and spent, and the age of the coins. Each
needs every block database read from end to end, so a database is read for all of
them at once, while it is still in memory, rather than once for each.

It can be stopped at any moment, and the same command goes on from there. What
one database contributes is stored in one transaction, with a note that it was
done.

Nothing may change the main chain while this runs. The databases are opened
with the promise that they stay as they are, so a change would give wrong
numbers rather than an error. ``chain.db`` is looked at again before anything is
stored, and the run stops if it is not the file it started with.
"""
from __future__ import annotations

import argparse
import signal
import sqlite3
import sys
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Iterator, NamedTuple, Sequence

from datagen import (
    coin_age_database,
    coins_database,
    databases,
    fees_database,
    paths,
    thermal_guard,
)

# Each has a DATABASE, a SCHEMA, a read and a store.
AGGREGATIONS = (fees_database, coins_database, coin_age_database)


class Task(NamedTuple):
    """One block database, and which aggregations still need it."""

    database: Path
    wanted: tuple[ModuleType, ...]


class Update(NamedTuple):
    """What a run did, so a caller can check rather than read the output."""

    processed: list[str]
    skipped: list[str]


def update(
    aggregations: Sequence[ModuleType] = AGGREGATIONS,
    *,
    at_once: int = 1,
    pattern: str = databases.BLOCK_DATABASE_PATTERN,
    verbose: bool = True,
) -> Update:
    """Bring the aggregations up to date with the block databases.

    Args:
        aggregations: which of them; all, when left out.
        at_once: how many block databases to read at the same time.
        pattern: which block databases to consider.
        verbose: print each database as it is stored.

    Returns:
        Which databases were read, and which every aggregation already had.

    Raises:
        RuntimeError: the main chain changed during the run. What was stored
            before that is right, and the next run goes on from there.
    """
    if at_once < 1:
        raise ValueError(f"at_once must be one database or more, got {at_once}.")
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)

    with ExitStack() as opened:
        connections = {}
        for aggregation in aggregations:
            connection = opened.enter_context(databases.open_writable(aggregation.DATABASE()))
            connection.executescript(aggregation.SCHEMA)
            connections[aggregation] = connection

        chain = _state_of_chain()
        wanted: dict[Path, list[ModuleType]] = {}
        skipped: set[str] = set()
        for aggregation, connection in connections.items():
            recorded = dict(connection.execute("SELECT db_file, blocks FROM db_progress"))
            work = databases.pending(recorded, pattern=pattern)
            skipped.update(work.skipped)
            for database, _ in work.todo:
                wanted.setdefault(database, []).append(aggregation)
        tasks = [Task(database, tuple(wanted[database])) for database in sorted(wanted)]

        # The same for every database, and a second's work, so it is read once.
        by_day = any(coin_age_database in task.wanted for task in tasks)
        days = coin_age_database.day_of_height() if by_day else []
        processed: list[str] = []
        for task, results in _read_all(tasks, days, at_once, verbose):
            if _state_of_chain() != chain:
                raise RuntimeError(
                    f"{paths.chain_db()} changed during the run, so what was just read "
                    f"cannot be trusted and was not stored. Run this again when nothing "
                    f"else is updating the databases."
                )
            for aggregation, result in zip(task.wanted, results):
                aggregation.store(connections[aggregation], task.database.name, result)
            processed.append(task.database.name)
            if verbose:
                print(
                    f"{datetime.now():%H:%M:%S} {len(processed)}/{len(tasks)}: {task.database.name}",
                    flush=True,
                )

    return Update(processed=processed, skipped=sorted(skipped - set(processed)))


def _read_all(
    tasks: Sequence[Task], days: Sequence[int], at_once: int, verbose: bool
) -> Iterator[tuple[Task, list[Any]]]:
    """Read the databases, ``at_once`` at a time, in whatever order they finish."""
    if at_once == 1:
        for task in tasks:
            thermal_guard.wait_until_cool(verbose=verbose)
            yield task, _read(task.database, _reads(task), days)
        return

    waiting = list(reversed(tasks))
    with ProcessPoolExecutor(at_once, initializer=_leave_stopping_to_the_parent) as processes:
        running = {}
        while waiting or running:
            while waiting and len(running) < at_once:
                thermal_guard.wait_until_cool(verbose=verbose)
                task = waiting.pop()
                running[processes.submit(_read, task.database, _reads(task), days)] = task
            for future in wait(running, return_when=FIRST_COMPLETED).done:
                yield running.pop(future), future.result()


def _reads(task: Task) -> list[Callable[..., Any]]:
    """What another process is told to call: a module cannot be sent to one."""
    return [aggregation.read for aggregation in task.wanted]


def _read(database: Path, reads: Sequence[Callable[..., Any]], days: Sequence[int]) -> list[Any]:
    return [read(database, days) for read in reads]


def _leave_stopping_to_the_parent() -> None:
    """Ctrl+C reaches every process; only the one that stores has to act on it."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _state_of_chain() -> tuple[int, int, int] | None:
    try:
        state = paths.chain_db().stat()
    except FileNotFoundError:
        return None
    return state.st_ino, state.st_size, state.st_mtime_ns


def main(argv: Sequence[str] | None = None) -> int:
    """Run the update from the command line, and return the exit status."""
    parser = argparse.ArgumentParser(
        prog="python -m datagen.spending_databases", description=__doc__.splitlines()[0]
    )
    parser.add_argument(
        "--at-once", type=int, default=1, metavar="N",
        help="read N block databases at the same time (default: 1)",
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
        print(f"up to date: {len(done.processed)} databases read, {len(done.skipped)} already done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
