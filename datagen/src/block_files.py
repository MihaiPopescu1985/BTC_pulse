"""Turn the node's block files into one database each, and record them in the chain.

A ``blk*.dat`` file is handed to the crawler, which prints the SQL for the
blocks, transactions and outputs it holds. That SQL is loaded into a database
named after the file, and the file's blocks are then copied into ``chain.db``,
which is what later makes the main chain resolvable across files.

The order within a file is deliberate: the database, then the chain, then the
progress pointer. A run interrupted anywhere repeats the whole file, and
repeating is harmless because every insert ignores a row that is already there.
Advancing the pointer earlier would leave a file parsed but never recorded in
the chain, and nothing would come back for it.

The recorded pointer is re-parsed rather than skipped, because the newest block
file is the one the node is still appending to.

**The crawler's output is piped straight into the loader.** It is large -- a
96 MB block file produces over 260 MB of SQL -- and holding it in memory meant
three copies of that at once. Piping also lets the crawler and the loader work
at the same time, so a file finishes sooner than when one waited for the other.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from datagen import paths, sync_progress, thermal_guard

BLOCK_FILE_PATTERN = "blk*.dat"
DATABASE_SUFFIX = ".db"

# The loader. Chosen over the sqlite3 module because it parses and applies a
# stream of statements roughly twice as fast, and a full rebuild is thousands of
# files; the module would add days to it.
LOADER_COMMAND = "sqlite3"

# -bail stops at the first statement the loader rejects. Without it the loader
# reports the error, carries on, and reaches the COMMIT, so a file with one bad
# statement is committed without the rest of it -- measured: 1 row of 2 kept,
# and still a non-zero exit. With it, the transaction is never committed and the
# database is left exactly as it was.
LOADER_FLAGS = ("-bail",)

# Foreign keys are enabled before the transaction opens. Inside one the pragma
# is silently a no-op, so declaring it there enforces nothing.
LOAD_PROLOGUE = b"PRAGMA foreign_keys = ON;\nBEGIN TRANSACTION;\n"
LOAD_EPILOGUE = b"\nCOMMIT;\n"

COPY_CHUNK = 1 << 20

WRITABLE_MODE = 0o666
READ_ONLY_MODE = 0o444

PER_FILE_SCHEMA = """
    CREATE TABLE IF NOT EXISTS block (
        hash BLOB PRIMARY KEY ON CONFLICT IGNORE,
        prev_hash BLOB,
        time INTEGER
    );
    CREATE TABLE IF NOT EXISTS tx (
        block_hash BLOB REFERENCES block(hash),
        hash BLOB PRIMARY KEY ON CONFLICT IGNORE
    );
    CREATE TABLE IF NOT EXISTS out (
        tx_hash BLOB REFERENCES tx(hash),
        count INTEGER,
        amount INTEGER,
        pub_key BLOB,
        UNIQUE(tx_hash, count) ON CONFLICT IGNORE
    );
"""

CHAIN_SCHEMA = """
    CREATE TABLE IF NOT EXISTS block (
        hash BLOB PRIMARY KEY ON CONFLICT IGNORE,
        prev_hash BLOB NOT NULL,
        time INTEGER,
        db_file TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS block_prev ON block(prev_hash);
"""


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


def parse_pending(*, verbose: bool = True) -> list[Path]:
    """Parse every block file not yet done, and return the databases written."""
    paths.require_dir(paths.blocks_dir(), variable=paths.BLOCKS_DIR_VARIABLE)
    paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)
    _require_loader()

    progress = sync_progress.load()
    written: list[Path] = []

    for dat_file in pending_files(progress):
        thermal_guard.wait_until_cool(verbose=verbose)
        if verbose:
            print(f"{datetime.now()} parsing {dat_file}", flush=True)

        written.append(parse_one(dat_file))

        progress[sync_progress.LAST_DAT_FILE] = str(dat_file)
        sync_progress.save(progress)

    return written


def parse_one(dat_file: Path) -> Path:
    """Parse one block file into its database and record its blocks in the chain.

    Does not touch the progress pointer: the caller advances that once the file
    is fully absorbed.
    """
    database = database_for(dat_file)
    if not database.exists():
        create_database(database)

    os.chmod(database, WRITABLE_MODE)
    try:
        load_crawler_output(database, dat_file)
    finally:
        os.chmod(database, READ_ONLY_MODE)

    add_to_chain(database)
    return database


def create_database(database: Path) -> None:
    """Create an empty per-file database with the schema the crawler writes into."""
    connection = sqlite3.connect(str(database))
    try:
        connection.executescript(PER_FILE_SCHEMA)
        connection.commit()
    finally:
        connection.close()


def load_crawler_output(database: Path, dat_file: Path) -> None:
    """Run the crawler over ``dat_file`` and load what it prints into ``database``.

    The whole file is one transaction, so a failure leaves the database as it
    was rather than half loaded.

    Raises:
        RuntimeError: either the crawler or the loader failed. Partial output is
            never committed.
    """
    crawler_binary = paths.crawl_binary()
    if not crawler_binary.is_file():
        raise FileNotFoundError(
            f"the crawler is not at {crawler_binary}. Build it, or set "
            f"{paths.DATABASE_DIR_VARIABLE} to where it is."
        )

    # Error streams go to files rather than pipes: a pipe nobody is draining
    # fills up and stops the process writing to it, while this code is busy
    # copying the other stream.
    with tempfile.TemporaryFile() as crawler_errors, tempfile.TemporaryFile() as loader_errors:
        crawler = subprocess.Popen(
            [str(crawler_binary), str(dat_file)],
            stdout=subprocess.PIPE,
            stderr=crawler_errors,
        )
        loader = subprocess.Popen(
            [LOADER_COMMAND, *LOADER_FLAGS, str(database)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=loader_errors,
        )
        try:
            try:
                loader.stdin.write(LOAD_PROLOGUE)
                shutil.copyfileobj(crawler.stdout, loader.stdin, length=COPY_CHUNK)

                if crawler.wait() != 0:
                    raise RuntimeError(
                        f"the crawler failed on {dat_file} (exit {crawler.returncode}): "
                        f"{_text(crawler_errors)}"
                    )

                loader.stdin.write(LOAD_EPILOGUE)
                loader.stdin.close()
            except BrokenPipeError:
                # The loader stopped before its input ran out, so it never saw
                # the COMMIT and nothing was written. Its own error says why.
                raise RuntimeError(
                    f"loading {dat_file.name} into {database.name} stopped early: "
                    f"{_text(loader_errors)}"
                ) from None

            if loader.wait() != 0:
                raise RuntimeError(
                    f"loading {dat_file.name} into {database.name} failed "
                    f"(exit {loader.returncode}): {_text(loader_errors)}"
                )
        finally:
            # Whatever happened, leave no pipe open and no process unreaped. An
            # unfinished transaction dies with the loader, so a failure commits
            # nothing.
            _close_quietly(crawler.stdout)
            _close_quietly(loader.stdin)
            _stop(crawler)
            _stop(loader)


def add_to_chain(database: Path) -> None:
    """Copy one database's blocks into the chain, noting which file they came from.

    A block written into two block files keeps the first one it was seen in,
    which becomes the database that counts it. Running this again for the same
    database changes nothing.
    """
    chain = sqlite3.connect(str(paths.chain_db()))
    try:
        chain.executescript(CHAIN_SCHEMA)
        chain.execute("ATTACH DATABASE ? AS source;", (str(database),))
        try:
            chain.execute(
                "INSERT INTO block (hash, prev_hash, time, db_file) "
                "SELECT hash, prev_hash, time, ? FROM source.block;",
                (database.name,),
            )
            chain.commit()
        finally:
            chain.execute("DETACH DATABASE source;")
    finally:
        chain.close()


def _require_loader() -> None:
    if shutil.which(LOADER_COMMAND) is None:
        raise FileNotFoundError(
            f"the {LOADER_COMMAND} command is needed to load the crawler's output "
            f"and is not on PATH."
        )


def _close_quietly(stream) -> None:
    """Close a pipe, accepting that the process at the other end may be gone."""
    if stream is None or stream.closed:
        return
    try:
        stream.close()
    except OSError:
        pass


def _stop(process: subprocess.Popen) -> None:
    """Make sure a process is finished and collected."""
    if process.poll() is None:
        process.kill()
    process.wait()


def _text(stream) -> str:
    stream.seek(0)
    return stream.read().decode("utf-8", "replace").strip() or "(no output)"
