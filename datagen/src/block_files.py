"""Bring the per-file databases up to date with the node's block files.

Each ``blk*.dat`` file becomes one database, named after it, and its blocks are
then recorded in ``chain.db``, which is what makes the main chain resolvable
across files.

The order within a file is deliberate: the database, then the chain, then the
progress pointer. A run interrupted anywhere repeats the whole file, and
repeating adds only what is missing. Advancing the pointer earlier would leave
a file parsed but never recorded in the chain, and nothing would come back for
it.

The recorded pointer is parsed again rather than skipped, because the newest
block file is the one the node is still appending to. So is an earlier file
while a block in it lacks its undo data.

Several files can be loaded at once, each by a process of its own. They are
still recorded one at a time and in the order of the files: a block held by two
of them belongs to the first, and the pointer says that everything before it is
done.
"""
from __future__ import annotations

import shutil
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from datetime import datetime
from pathlib import Path
from typing import Iterator, Sequence

from datagen import block_database, chain_database, paths, sync_progress, thermal_guard

BLOCK_FILE_PATTERN = "blk*.dat"
DATABASE_SUFFIX = ".db"

# Below this much room on the database drive no further file is started. A file
# takes well under a gigabyte, so this is mostly room for everything else there.
MIN_FREE_BYTES = 20 * 10**9


def all_block_files() -> list[Path]:
    """Every block file the node has written, in order."""
    return sorted(paths.blocks_dir().glob(BLOCK_FILE_PATTERN))


def pending_files(progress: dict | None = None) -> list[Path]:
    """The block files still to parse, starting at the one recorded as last done.

    Raises:
        ValueError: the recorded file is not among those present. Carrying on
            would silently re-parse the entire chain, which takes days, so the
            mismatch is reported instead.
    """
    progress = sync_progress.load() if progress is None else progress
    found = all_block_files()
    if not found:
        return []

    recorded = progress.get(sync_progress.LAST_DAT_FILE)
    if recorded is None:
        return found

    recorded_path = Path(recorded)
    if recorded_path not in found:
        raise ValueError(
            f"the last parsed block file recorded in {sync_progress.path()} is "
            f"{recorded_path}, which is not among the {len(found)} files in "
            f"{paths.blocks_dir()}. Parsing would start over from the first block. "
            f"Check {paths.BLOCKS_DIR_VARIABLE} before continuing."
        )
    return found[found.index(recorded_path):]


def database_for(dat_file: Path) -> Path:
    """The database that holds one block file's contents."""
    return paths.database_dir() / f"{dat_file.stem}{DATABASE_SUFFIX}"


def files_awaiting_undo() -> list[Path]:
    """The block files holding a block whose undo data is still to come."""
    waiting = chain_database.awaiting_undo()
    return [path for path in all_block_files() if database_for(path).name in waiting]


def parse_pending(*, at_once: int = 1, verbose: bool = True) -> list[Path]:
    """Parse every block file not yet finished, and return the databases written.

    Args:
        at_once: how many files to load at the same time.
        verbose: print each file as it is started.

    Raises:
        RuntimeError: a file could not be loaded, or the database drive is
            nearly full. What was recorded before that stays, and the next run
            goes on from there.
    """
    if at_once < 1:
        raise ValueError(f"at_once must be one file or more, got {at_once}.")
    paths.require_dir(paths.blocks_dir(), variable=paths.BLOCKS_DIR_VARIABLE)
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)

    progress = sync_progress.load()
    waiting = files_awaiting_undo()
    pending = pending_files(progress)
    written: list[Path] = []

    behind = [path for path in waiting if path not in pending]
    for dat_file, loaded in _load_all(behind + pending, at_once, verbose):
        written.append(_record(dat_file, loaded, verbose=verbose))

        # A file read again for its undo data is behind the pointer already.
        if len(written) > len(behind):
            progress[sync_progress.LAST_DAT_FILE] = str(dat_file)
            sync_progress.save(progress)

    return written


def parse_one(dat_file: Path, *, verbose: bool = True) -> Path:
    """Parse one block file into its database and record its blocks in the chain.

    Does not touch the progress pointer: the caller advances that once the file
    is fully absorbed.
    """
    return _record(dat_file, _load(dat_file), verbose=verbose)


def _load_all(
    dat_files: Sequence[Path], at_once: int, verbose: bool
) -> Iterator[tuple[Path, block_database.Loaded]]:
    """Load the files, ``at_once`` at a time, and yield them in the order given."""
    def ready(number: int) -> Path:
        thermal_guard.wait_until_cool(verbose=verbose)
        _require_room()
        dat_file = dat_files[number]
        if verbose:
            print(f"{datetime.now()} parsing {dat_file} ({number + 1}/{len(dat_files)})", flush=True)
        return dat_file

    if at_once == 1:
        for number in range(len(dat_files)):
            dat_file = ready(number)
            yield dat_file, _load(dat_file)
        return

    with ProcessPoolExecutor(at_once) as processes:
        loading: dict[int, Future] = {}  # started and not yet yielded
        started = 0
        for number, dat_file in enumerate(dat_files):
            while number not in loading or not loading[number].done():
                running = [future for future in loading.values() if not future.done()]
                if started < len(dat_files) and len(running) < at_once:
                    loading[started] = processes.submit(_load, ready(started))
                    started += 1
                else:
                    wait(running, return_when=FIRST_COMPLETED)
            yield dat_file, loading.pop(number).result()


def _load(dat_file: Path) -> block_database.Loaded:
    return block_database.load(dat_file, database_for(dat_file))


def _record(dat_file: Path, loaded: block_database.Loaded, *, verbose: bool) -> Path:
    database = database_for(dat_file)
    if verbose and loaded.unmatched_undo:
        print(
            f"{dat_file.name}: undo records that fit no block: "
            f"{len(loaded.unmatched_undo)}. The first: {loaded.unmatched_undo[0]}",
            flush=True,
        )
    chain_database.record(database)
    return database


def _require_room() -> None:
    free = shutil.disk_usage(paths.database_dir()).free
    if free < MIN_FREE_BYTES:
        raise RuntimeError(
            f"only {free / 10**9:.1f} GB left on the drive holding {paths.database_dir()}, "
            f"and {MIN_FREE_BYTES / 10**9:.0f} GB are kept free. Make room and run this "
            f"again: it goes on from the last file recorded."
        )
