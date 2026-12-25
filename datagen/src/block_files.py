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
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from datagen import block_database, chain_database, paths, sync_progress, thermal_guard

BLOCK_FILE_PATTERN = "blk*.dat"
DATABASE_SUFFIX = ".db"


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


def parse_pending(*, verbose: bool = True) -> list[Path]:
    """Parse every block file not yet finished, and return the databases written."""
    paths.require_dir(paths.blocks_dir(), variable=paths.BLOCKS_DIR_VARIABLE)
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)

    progress = sync_progress.load()
    waiting = files_awaiting_undo()
    pending = pending_files(progress)
    written: list[Path] = []

    for dat_file in [path for path in waiting if path not in pending] + pending:
        thermal_guard.wait_until_cool(verbose=verbose)
        if verbose:
            print(f"{datetime.now()} parsing {dat_file}", flush=True)

        written.append(parse_one(dat_file, verbose=verbose))

        # A file read again for its undo data is behind the pointer already.
        if dat_file in pending:
            progress[sync_progress.LAST_DAT_FILE] = str(dat_file)
            sync_progress.save(progress)

    return written


def parse_one(dat_file: Path, *, verbose: bool = True) -> Path:
    """Parse one block file into its database and record its blocks in the chain.

    Does not touch the progress pointer: the caller advances that once the file
    is fully absorbed.
    """
    database = database_for(dat_file)
    loaded = block_database.load(dat_file, database)
    if verbose and loaded.unmatched_undo:
        print(
            f"{dat_file.name}: undo records that fit no block: "
            f"{len(loaded.unmatched_undo)}. The first: {loaded.unmatched_undo[0]}",
            flush=True,
        )
    chain_database.record(database)
    return database
