"""Tests for the record of every stored block, and for what still lacks undo data."""
from __future__ import annotations

import sqlite3

import pytest

from datagen import block_database, chain_database, main_chain, paths

pytestmark = pytest.mark.usefixtures("temporary_database_dir")


def block_hash(number: int) -> bytes:
    """A stand-in block hash. Zero is the parent of the genesis block."""
    return number.to_bytes(32, "big")


@pytest.fixture
def store(temporary_database_dir):
    """Write a block database from ``(block, parent, undo)`` rows and record it."""
    def _store(name: str, blocks) -> None:
        path = temporary_database_dir / name
        path.unlink(missing_ok=True)
        connection = sqlite3.connect(path)
        try:
            for table in block_database.SCHEMA:
                connection.execute(table)
            connection.executemany(
                "INSERT INTO block (hash, prev_hash, time, bits, size, coinbase, undo) "
                "VALUES (?, ?, ?, 1, 1, X'', ?)",
                [(block_hash(b), block_hash(p), 1_000 + b, undo) for b, p, undo in blocks],
            )
            connection.commit()
        finally:
            connection.close()
        chain_database.record(path)

    return _store


def recorded() -> list[tuple]:
    connection = sqlite3.connect(f"file:{paths.chain_db()}?mode=ro", uri=True)
    try:
        return [
            (int.from_bytes(hash_, "big"), int.from_bytes(prev, "big"), time, db_file, undo)
            for hash_, prev, time, db_file, undo in connection.execute(
                "SELECT hash, prev_hash, time, db_file, undo FROM block ORDER BY hash"
            )
        ]
    finally:
        connection.close()


def straight(first: int, last: int, undo: int = 1):
    return [(block, block - 1, undo) for block in range(first, last + 1)]


# --- recording --------------------------------------------------------------


def test_every_block_is_recorded_with_its_database(store):
    store("blk00000.db", [(1, 0, 0), (2, 1, 1)])
    store("blk00001.db", [(3, 2, 1)])

    assert recorded() == [
        (1, 0, 1001, "blk00000.db", 0),
        (2, 1, 1002, "blk00000.db", 1),
        (3, 2, 1003, "blk00001.db", 1),
    ]


def test_recording_again_adds_new_blocks_and_new_undo_data(store):
    store("blk00000.db", [(1, 0, 0), (2, 1, 0)])
    store("blk00000.db", [(1, 0, 0), (2, 1, 1), (3, 2, 0)])

    assert [(row[0], row[4]) for row in recorded()] == [(1, 0), (2, 1), (3, 0)]


def test_undo_data_once_recorded_is_not_taken_back(store):
    store("blk00000.db", [(2, 1, 1)])
    store("blk00000.db", [(2, 1, 0)])

    assert recorded()[0][4] == 1


def test_a_block_in_two_databases_belongs_to_the_first(store):
    """Its spent coins are read from there, so the copy cannot vouch for them."""
    store("blk00000.db", [(2, 1, 0)])
    store("blk00001.db", [(2, 1, 1)])

    assert recorded() == [(2, 1, 1002, "blk00000.db", 0)]


def test_the_main_chain_is_resolved_from_the_record(store):
    store("blk00000.db", straight(1, 9))

    assert main_chain.rebuild(verbose=False).counted == 3


# --- what is waited for -----------------------------------------------------


def test_nothing_is_awaited_before_anything_is_stored():
    assert chain_database.awaiting_undo() == {}


def test_the_genesis_block_is_never_waited_for(store):
    store("blk00000.db", [(1, 0, 0), *straight(2, 20)])
    main_chain.rebuild(verbose=False)

    assert chain_database.awaiting_undo() == {}


def test_a_database_is_awaited_until_the_last_of_its_undo_data_comes(store):
    store("blk00000.db", [*straight(1, 4), (5, 4, 0), (6, 5, 0)])
    store("blk00001.db", straight(7, 20))
    main_chain.rebuild(verbose=False)
    assert chain_database.awaiting_undo() == {"blk00000.db": 2}

    store("blk00000.db", [*straight(1, 5), (6, 5, 0)])
    assert chain_database.awaiting_undo() == {"blk00000.db": 1}

    store("blk00000.db", straight(1, 6))
    assert chain_database.awaiting_undo() == {}


def test_blocks_are_awaited_before_the_main_chain_is_resolved(store):
    store("blk00000.db", straight(1, 3, undo=0))

    assert chain_database.awaiting_undo() == {"blk00000.db": 2}


def test_a_stale_block_is_waited_for_only_until_its_height_settles(store):
    # 100 competes with 11, and 101 builds on it. A block settles with six on top.
    store("blk00000.db", [*straight(1, 13), (100, 10, 0), (101, 100, 0)])
    main_chain.rebuild(verbose=False)
    assert chain_database.awaiting_undo() == {"blk00000.db": 2}

    store("blk00001.db", straight(14, 17))
    main_chain.rebuild(verbose=False)
    assert chain_database.awaiting_undo() == {"blk00000.db": 1}

    store("blk00002.db", straight(18, 20))
    main_chain.rebuild(verbose=False)
    assert chain_database.awaiting_undo() == {}


def test_a_block_at_the_tip_is_waited_for(store):
    store("blk00000.db", [*straight(1, 19), (20, 19, 0)])
    main_chain.rebuild(verbose=False)

    assert chain_database.awaiting_undo() == {"blk00000.db": 1}


def test_a_block_whose_parent_is_not_stored_is_waited_for(store):
    store("blk00000.db", [*straight(1, 20), (50, 49, 0)])
    main_chain.rebuild(verbose=False)

    assert chain_database.awaiting_undo() == {"blk00000.db": 1}


def test_databases_are_listed_in_order(store):
    store("blk00002.db", [(3, 2, 0)])
    store("blk00001.db", [(2, 1, 0)])

    assert list(chain_database.awaiting_undo()) == ["blk00001.db", "blk00002.db"]
