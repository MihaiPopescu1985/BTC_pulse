"""Load one block file into one database: its blocks, transactions, outputs and spent coins.

Blocks and transactions are numbered within the database, and everything that
refers to one uses its number. A number means nothing in another database; a
hash does.

Loading a file again adds what is new in it and changes nothing else.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable, NamedTuple

from datagen import paths

WRITABLE_MODE = 0o666
READ_ONLY_MODE = 0o444

SCHEMA = (
    # undo is 1 once the coins the block spent are known, even if it spent none.
    """
    CREATE TABLE IF NOT EXISTS block (
        id INTEGER PRIMARY KEY,
        hash BLOB NOT NULL UNIQUE,
        prev_hash BLOB NOT NULL,
        time INTEGER NOT NULL,
        bits INTEGER NOT NULL,
        size INTEGER NOT NULL,
        coinbase BLOB NOT NULL,
        undo INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tx (
        id INTEGER PRIMARY KEY,
        block_id INTEGER NOT NULL REFERENCES block(id),
        hash BLOB NOT NULL UNIQUE,
        size INTEGER NOT NULL,
        weight INTEGER NOT NULL
    )
    """,
    # script is NULL when it only carried data. An empty script is a real one.
    """
    CREATE TABLE IF NOT EXISTS out (
        tx_id INTEGER NOT NULL REFERENCES tx(id),
        position INTEGER NOT NULL,
        amount INTEGER NOT NULL,
        script BLOB,
        PRIMARY KEY (tx_id, position)
    ) WITHOUT ROWID
    """,
    # prev_tx_hash and prev_position name the output that was spent, which is
    # usually in another database. height is where that output was created.
    """
    CREATE TABLE IF NOT EXISTS spent (
        tx_id INTEGER NOT NULL REFERENCES tx(id),
        position INTEGER NOT NULL,
        prev_tx_hash BLOB NOT NULL,
        prev_position INTEGER NOT NULL,
        amount INTEGER NOT NULL,
        script BLOB NOT NULL,
        height INTEGER NOT NULL,
        coinbase INTEGER NOT NULL,
        PRIMARY KEY (tx_id, position)
    ) WITHOUT ROWID
    """,
    # Every block that holds a transaction found in more than one of them.
    # tx.block_id is the one it counts in, as far as is known.
    """
    CREATE TABLE IF NOT EXISTS shared (
        tx_id INTEGER NOT NULL REFERENCES tx(id),
        block_id INTEGER NOT NULL REFERENCES block(id),
        PRIMARY KEY (tx_id, block_id)
    ) WITHOUT ROWID
    """,
)

# The statements understood, columns included: a column that moved must stop the
# load rather than end up under another name.
BLOCK = b"insert into block (hash, prev_hash, time, bits, size, coinbase)"
TRANSACTION = b"insert into tx (block_hash, hash, size, weight)"
OUTPUT = b"insert into out (tx_hash, count, amount, pub_key)"
SPENT = (
    b"insert into spent (block_hash, tx_hash, tx_index, input_index, "
    b"prev_tx_hash, prev_vout, amount, pub_key, height, coinbase)"
)
UNDO_START = b"update block set undo = 1 where hash = X'"
VALUES = b" values ("

DATA_ONLY = b"\x6a"  # OP_RETURN: nothing after it can ever be spent
MAX_SCRIPT_BYTES = 10_000  # nor can an output whose script is longer than this

UNMATCHED_UNDO = "Rev record at byte "

BATCH = 50_000


class Loaded(NamedTuple):
    """What the database holds after a load."""

    blocks: int
    blocks_without_undo: int
    transactions: int
    # What the crawler said about each undo record it could give to no block.
    unmatched_undo: tuple[str, ...] = ()


def load(dat_file: Path, database: Path) -> Loaded:
    """Load ``dat_file``, and the undo file beside it if there is one.

    All of it is one transaction: a failure leaves the database as it was, and
    leaves none behind if there was none.

    Raises:
        FileNotFoundError: the crawler is not where it is expected.
        RuntimeError: the crawler failed, or printed something unexpected.
    """
    command = _command(dat_file)
    existed = database.exists()
    if existed:
        os.chmod(database, WRITABLE_MODE)
    try:
        with tempfile.TemporaryFile() as errors:
            crawler = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors)
            try:
                return _load(crawler, errors, dat_file, database)
            finally:
                crawler.stdout.close()
                if crawler.poll() is None:
                    crawler.kill()
                crawler.wait()
    except BaseException:
        if not existed:
            database.unlink(missing_ok=True)
        raise
    finally:
        if database.exists():
            os.chmod(database, READ_ONLY_MODE)


def undo_file_for(dat_file: Path) -> Path:
    """The undo file that goes with a block file: ``rev00012.dat`` for ``blk00012.dat``."""
    return dat_file.with_name(dat_file.name.replace("blk", "rev", 1))


def _command(dat_file: Path) -> list[str]:
    binary = paths.crawl_binary()
    if not binary.is_file():
        raise FileNotFoundError(
            f"the crawler is not at {binary}. Build it, or set "
            f"{paths.DATABASE_DIR_VARIABLE} to where it is."
        )
    command = [str(binary), str(dat_file), "sql", "--details"]
    undo_file = undo_file_for(dat_file)
    if undo_file.is_file():
        command += ["--rev", str(undo_file), "--rev-allow-orphans"]
    return command


def _load(crawler: subprocess.Popen, errors, dat_file: Path, database: Path) -> Loaded:
    connection = sqlite3.connect(str(database), isolation_level=None)
    try:
        # Has no effect inside a transaction, so it comes first.
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN")
        try:
            for table in SCHEMA:
                connection.execute(table)
            _insert(connection, crawler.stdout)
            failed = crawler.wait() != 0
            errors.seek(0)
            message = errors.read().decode("utf-8", "replace").strip()
            if failed:
                raise RuntimeError(
                    f"the crawler failed on {dat_file} (exit {crawler.returncode}): "
                    f"{message or '(no output)'}"
                )
            loaded = Loaded(
                *connection.execute("SELECT count(*), count(*) - ifnull(sum(undo), 0) FROM block").fetchone(),
                connection.execute("SELECT count(*) FROM tx").fetchone()[0],
                tuple(line for line in message.splitlines() if line.startswith(UNMATCHED_UNDO)),
            )
            connection.execute("COMMIT")
        except BaseException:
            connection.execute("ROLLBACK")
            raise
    finally:
        connection.close()
    return loaded


def _insert(connection: sqlite3.Connection, lines: Iterable[bytes]) -> None:
    # Hashes are keyed as the crawler spells them, which saves decoding each
    # one again for every row that refers to it.
    block_ids = _known_ids(connection, "block")
    tx_ids = _known_ids(connection, "tx")
    # Which block each transaction is under, by its number less one.
    block_of = [block for block, in connection.execute("SELECT block_id FROM tx ORDER BY id")]
    transactions: list[tuple] = []
    outputs: list[tuple] = []
    spent: list[tuple] = []
    shared: list[tuple] = []

    def flush() -> None:
        connection.executemany("INSERT INTO tx VALUES (?, ?, ?, ?, ?)", transactions)
        connection.executemany("INSERT INTO out VALUES (?, ?, ?, ?)", outputs)
        connection.executemany("INSERT OR IGNORE INTO spent VALUES (?, ?, ?, ?, ?, ?, ?, ?)", spent)
        connection.executemany("INSERT OR IGNORE INTO shared VALUES (?, ?)", shared)
        transactions.clear()
        outputs.clear()
        spent.clear()
        shared.clear()

    # The transaction whose outputs are being read, and its number, or None when
    # it was stored before: a hash is stored with the first block it was seen in.
    current: bytes | None = None
    current_id: int | None = None

    for line in lines:
        head, separator, rest = line.partition(VALUES)
        if separator and rest.endswith(b");\n"):
            values = rest[:-3].split(b", ")
        elif line.startswith(UNDO_START) and line.endswith(b"';\n"):
            head, values = UNDO_START, [line[len(UNDO_START) - 2:-2]]
        else:
            raise _unexpected(line)

        try:
            if head == OUTPUT:
                tx_hash, position, amount, script = values
                if tx_hash != current:
                    raise _unexpected(line)
                if current_id is not None:
                    outputs.append((current_id, int(position), int(amount), _output_script(script)))
            elif head == SPENT:
                (_, tx_hash, _, position, prev_tx_hash, prev_position,
                 amount, script, height, coinbase) = values
                spent.append((
                    tx_ids[tx_hash], int(position), _blob(prev_tx_hash), int(prev_position),
                    int(amount), _blob(script), int(height), int(coinbase),
                ))
            elif head == TRANSACTION:
                block_hash, current, size, weight = values
                block_id = block_ids[block_hash]
                if current in tx_ids:
                    current_id = None
                    number = tx_ids[current]
                    if block_of[number - 1] != block_id:
                        shared += [(number, block_of[number - 1]), (number, block_id)]
                else:
                    current_id = tx_ids[current] = len(tx_ids) + 1
                    block_of.append(block_id)
                    transactions.append(
                        (current_id, block_id, _blob(current), int(size), int(weight))
                    )
            elif head == BLOCK:
                block_hash, prev_hash, time, bits, size, coinbase = values
                if block_hash not in block_ids:
                    block_ids[block_hash] = len(block_ids) + 1
                    connection.execute(
                        "INSERT INTO block VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
                        (block_ids[block_hash], _blob(block_hash), _blob(prev_hash),
                         int(time), int(bits), int(size), _blob(coinbase)),
                    )
            elif head == UNDO_START:
                connection.execute(
                    "UPDATE block SET undo = 1 WHERE id = ?", (block_ids[values[0]],)
                )
            else:
                raise _unexpected(line)
        except (KeyError, ValueError) as problem:
            raise _unexpected(line) from problem

        if len(outputs) + len(spent) >= BATCH:
            flush()
    flush()


def _known_ids(connection: sqlite3.Connection, table: str) -> dict[bytes, int]:
    """The number of every hash already stored. Numbers run from 1 without a gap."""
    return {
        b"X'%s'" % hash_.hex().upper().encode(): number
        for number, hash_ in connection.execute(f"SELECT id, hash FROM {table}")
    }


def _blob(literal: bytes) -> bytes:
    if literal[:2] != b"X'" or literal[-1:] != b"'":
        raise ValueError(f"not a blob: {literal[:20]!r}")
    return bytes.fromhex(literal[2:-1].decode())


def _output_script(literal: bytes) -> bytes | None:
    script = _blob(literal)
    return None if script[:1] == DATA_ONLY else script


def _unexpected(line: bytes) -> RuntimeError:
    text = line[:200].decode("utf-8", "replace").strip()
    return RuntimeError(f"the crawler printed a line this does not understand: {text}")
