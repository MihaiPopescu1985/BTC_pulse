"""Shared test fixtures for datagen.

Tests here run without a Bitcoin node, without the SQLite databases and without
network access. Anything that needs one of those is either given a temporary
file built by the test itself, or is not tested here.
"""
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    """Directory holding small, hand-written sample datasets."""
    return FIXTURES_DIR


@pytest.fixture
def write_json(tmp_path: Path):
    """Write a payload to a temporary JSON file and return its path.

    Takes the payload as text, not as an object, so a test can hand over
    malformed JSON on purpose.
    """
    def _write(name: str, text: str) -> Path:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return _write


@pytest.fixture
def temporary_database_dir(monkeypatch, tmp_path) -> Path:
    """Point the configured database directory at a temporary one.

    Also stubs out the thermal guard: there is no drive to protect here, and a
    real sensor reading would make the tests depend on the machine.
    """
    from datagen import paths, thermal_guard

    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))
    monkeypatch.setattr(thermal_guard, "wait_until_cool", lambda **_: None)
    return tmp_path


def block_hash(number: int) -> bytes:
    """A block or transaction hash standing in for a real one."""
    return number.to_bytes(32, "big")


@pytest.fixture
def block_database(temporary_database_dir):
    """Build a block database from ``(block number, block time, amounts)`` rows.

    Each amount becomes one transaction with a single output of that value, so
    a transaction's total output value is the amount itself.
    """
    import os
    import sqlite3

    from datagen import block_files

    def _write(name: str, blocks):
        path = temporary_database_dir / name
        transactions = 0
        connection = sqlite3.connect(path)
        try:
            connection.executescript(block_files.PER_FILE_SCHEMA)
            for number, when, amounts in blocks:
                connection.execute(
                    "INSERT INTO block (hash, prev_hash, time) VALUES (?, ?, ?)",
                    (block_hash(number), bytes(32), when),
                )
                for amount in amounts:
                    transactions += 1
                    tx_hash = block_hash(1_000_000 + transactions)
                    connection.execute(
                        "INSERT INTO tx (block_hash, hash) VALUES (?, ?)",
                        (block_hash(number), tx_hash),
                    )
                    connection.execute(
                        "INSERT INTO out (tx_hash, count, amount, pub_key) "
                        "VALUES (?, 0, ?, X'AB')",
                        (tx_hash, amount),
                    )
            connection.commit()
        finally:
            connection.close()
        os.chmod(path, 0o444)
        return path

    return _write


@pytest.fixture
def chain(temporary_database_dir):
    """Record which blocks are on the main chain, and in which database."""
    import sqlite3

    from datagen import paths

    def _write(entries):
        path = paths.chain_db()
        connection = sqlite3.connect(path)
        try:
            connection.execute("DROP TABLE IF EXISTS main_chain")
            connection.execute(
                "CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT)"
            )
            connection.executemany(
                "INSERT INTO main_chain (height, hash, db_file) VALUES (?, ?, ?)",
                [
                    (index, block_hash(number), db_file)
                    for index, (number, db_file) in enumerate(entries)
                ],
            )
            connection.commit()
        finally:
            connection.close()
        return path

    return _write
