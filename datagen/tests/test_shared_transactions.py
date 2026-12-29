"""Tests for giving a shared transaction to the block that counts."""
from __future__ import annotations

import os
import sqlite3
import stat

import pytest

from datagen import paths, shared_transactions
from datagen.block_database import SCHEMA

NAME = "blk00000.db"
LOST, WON, OTHER = 1, 2, 3


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


@pytest.fixture
def write(temporary_database_dir):
    """A database of blocks 1, 2 and 3, from what each transaction is under and shared by."""
    def _write(under, shared, *, name=NAME):
        path = temporary_database_dir / name
        connection = sqlite3.connect(path)
        for table in SCHEMA:
            connection.execute(table)
        connection.executemany(
            "INSERT INTO block VALUES (?, ?, X'', 0, 1, 1, X'', 1)",
            [(number, raw(number)) for number in (LOST, WON, OTHER)],
        )
        connection.executemany(
            "INSERT INTO tx VALUES (?, ?, ?, 1, 4)",
            [(tx, block, raw(100 + tx)) for tx, block in under.items()],
        )
        connection.executemany("INSERT INTO shared VALUES (?, ?)", shared)
        connection.commit()
        connection.close()
        os.chmod(path, 0o444)
        return path

    return _write


@pytest.fixture
def on_chain(temporary_database_dir):
    """Store the three blocks in the chain, and say which are on the main chain."""
    def _write(*numbers, name=NAME):
        connection = sqlite3.connect(paths.chain_db())
        connection.executescript("""
            DROP TABLE IF EXISTS block; DROP TABLE IF EXISTS main_chain;
            CREATE TABLE block (hash BLOB, db_file TEXT);
            CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT);
        """)
        connection.executemany(
            "INSERT INTO block VALUES (?, ?)", [(raw(n), name) for n in (LOST, WON, OTHER)]
        )
        connection.executemany(
            "INSERT INTO main_chain VALUES (?, ?, ?)",
            [(height, raw(n), name) for height, n in enumerate(numbers)],
        )
        connection.commit()
        connection.close()

    return _write


def under(path):
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return dict(connection.execute("SELECT id, block_id FROM tx"))
    finally:
        connection.close()


def settle():
    return shared_transactions.settle(verbose=False).moved


def test_a_shared_transaction_goes_to_the_block_that_counts(write, on_chain):
    path = write({1: LOST, 2: LOST, 3: WON}, [(1, LOST), (1, WON)])
    on_chain(WON, OTHER)

    assert settle() == {NAME: 1}
    assert under(path) == {1: WON, 2: LOST, 3: WON}, "one that is not shared stays"
    assert settle() == {}, "there is nothing left to do"


def test_it_moves_back_when_the_other_block_wins_after_all(write, on_chain):
    path = write({1: LOST}, [(1, LOST), (1, WON)])
    on_chain(WON)
    settle()
    on_chain(LOST)

    assert settle() == {NAME: 1}
    assert under(path) == {1: LOST}


def test_nothing_moves_before_the_chain_says_which_block_counts(write, on_chain):
    path = write({1: LOST}, [(1, LOST), (1, WON)])
    on_chain(OTHER)

    assert settle() == {}
    assert under(path) == {1: LOST}


def test_a_transaction_of_two_blocks_that_count_stays(write, on_chain):
    """Two pairs of blocks in the real chain hold the same reward."""
    path = write({1: WON}, [(1, WON), (1, OTHER)])
    on_chain(WON, OTHER)

    assert settle() == {}
    assert under(path) == {1: WON}


def test_a_block_that_counts_from_another_file_takes_nothing(write, on_chain):
    """That file has the transaction too, and it is counted from there."""
    path = write({1: LOST}, [(1, LOST), (1, WON)])
    on_chain(WON, name="blk00001.db")
    connection = sqlite3.connect(paths.chain_db())
    connection.execute("UPDATE block SET db_file = ?", (NAME,))
    connection.commit()
    connection.close()

    assert settle() == {}
    assert under(path) == {1: LOST}


def test_a_database_without_the_list_is_left_alone(write, on_chain):
    """Those loaded before there was one. It comes when the file is loaded again."""
    path = write({1: LOST}, [])
    os.chmod(path, 0o644)
    connection = sqlite3.connect(path)
    connection.execute("DROP TABLE shared")
    connection.commit()
    connection.close()
    on_chain(WON)

    assert settle() == {}


def test_the_database_is_left_read_only(write, on_chain):
    path = write({1: LOST}, [(1, LOST), (1, WON)])
    on_chain(WON)
    settle()

    assert stat.S_IMODE(path.stat().st_mode) == 0o444


def test_what_was_moved_is_said(write, on_chain, capsys):
    write({1: LOST}, [(1, LOST), (1, WON)])
    on_chain(WON)
    shared_transactions.settle()

    assert capsys.readouterr().out == (
        f"{NAME}: 1 transactions moved to the block on the main chain\n"
    )
