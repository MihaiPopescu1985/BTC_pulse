"""Tests for the per-day output totals database.

Each test builds its own block databases and chain, so no real drive is read.
"""
from __future__ import annotations

import os
import sqlite3
import stat

import pytest

from datagen import amounts_database, block_files, paths, thermal_guard

DAY_ONE = 1_600_000_000       # 2020-09-13 UTC
DAY_TWO = DAY_ONE + 86_400    # 2020-09-14 UTC


def block_hash(number: int) -> bytes:
    return number.to_bytes(32, "big")


@pytest.fixture(autouse=True)
def temporary_database_dir(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))
    monkeypatch.setattr(thermal_guard, "wait_until_cool", lambda **_: None)
    return tmp_path


@pytest.fixture
def block_database(temporary_database_dir):
    """A block database holding (block number, block time, output amount) rows."""

    def _write(name: str, blocks):
        path = temporary_database_dir / name
        connection = sqlite3.connect(path)
        try:
            connection.executescript(block_files.PER_FILE_SCHEMA)
            for number, when, amount in blocks:
                connection.execute(
                    "INSERT INTO block (hash, prev_hash, time) VALUES (?, ?, ?)",
                    (block_hash(number), bytes(32), when),
                )
                connection.execute(
                    "INSERT INTO tx (block_hash, hash) VALUES (?, ?)",
                    (block_hash(number), block_hash(number + 1000)),
                )
                connection.execute(
                    "INSERT INTO out (tx_hash, count, amount, pub_key) VALUES (?, 0, ?, X'AB')",
                    (block_hash(number + 1000), amount),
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

    def _write(entries):
        path = paths.chain_db()
        connection = sqlite3.connect(path)
        try:
            connection.execute("DROP TABLE IF EXISTS main_chain")
            connection.execute("CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT)")
            connection.executemany(
                "INSERT INTO main_chain (height, hash, db_file) VALUES (?, ?, ?)",
                [(index, block_hash(number), db_file) for index, (number, db_file) in enumerate(entries)],
            )
            connection.commit()
        finally:
            connection.close()
        return path

    return _write


def totals_by_day():
    connection = sqlite3.connect(f"file:{paths.amounts_db()}?mode=ro", uri=True)
    try:
        return dict(connection.execute("SELECT date, amount FROM days"))
    finally:
        connection.close()


def subtotals():
    connection = sqlite3.connect(f"file:{paths.amounts_db()}?mode=ro", uri=True)
    try:
        return connection.execute(
            "SELECT db_file, date, amount FROM db_days ORDER BY db_file, date"
        ).fetchall()
    finally:
        connection.close()


def recorded_counts():
    connection = sqlite3.connect(f"file:{paths.amounts_db()}?mode=ro", uri=True)
    try:
        return dict(connection.execute("SELECT db_file, main_blocks FROM db_progress"))
    finally:
        connection.close()


# --- the schema -------------------------------------------------------------


def test_the_schema_is_created(temporary_database_dir):
    amounts_database.ensure_schema()

    connection = sqlite3.connect(f"file:{paths.amounts_db()}?mode=ro", uri=True)
    try:
        objects = dict(
            connection.execute("SELECT name, type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )
    finally:
        connection.close()

    assert objects == {"db_days": "table", "db_progress": "table", "days": "view"}


def test_an_empty_file_left_behind_is_repaired(temporary_database_dir):
    """The file used to be the only thing checked, so this was never fixed."""
    sqlite3.connect(paths.amounts_db()).close()
    assert paths.amounts_db().stat().st_size == 0

    amounts_database.ensure_schema()

    assert recorded_counts() == {}, "the tables are there and readable"


def test_creating_the_schema_twice_is_harmless(temporary_database_dir):
    amounts_database.ensure_schema()
    amounts_database.ensure_schema()

    assert recorded_counts() == {}


def test_the_database_is_left_read_only(temporary_database_dir):
    amounts_database.ensure_schema()

    assert stat.S_IMODE(paths.amounts_db().stat().st_mode) == amounts_database.READ_ONLY_MODE


def test_the_superseded_format_is_refused(temporary_database_dir):
    """Running totals cannot be split back into per-database subtotals."""
    connection = sqlite3.connect(paths.amounts_db())
    connection.executescript("CREATE TABLE days (date TEXT, amount REAL);")
    connection.close()

    with pytest.raises(RuntimeError, match="superseded format"):
        amounts_database.ensure_schema()


# --- what counts ------------------------------------------------------------


def test_block_counts_come_from_the_main_chain(block_database, chain):
    chain([(1, "blk00000.db"), (2, "blk00000.db"), (3, "blk00001.db")])

    assert amounts_database.main_chain_block_counts() == {"blk00000.db": 2, "blk00001.db": 1}


def test_without_a_chain_the_totals_cannot_be_trusted():
    with pytest.raises(FileNotFoundError, match="main chain has to be resolved"):
        amounts_database.main_chain_block_counts()


def test_only_main_chain_blocks_are_totalled(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, 500), (2, DAY_ONE, 700)])
    chain([(1, "blk00000.db")])

    assert amounts_database.daily_totals(path) == [("2020-09-13", 500)]


def test_a_block_credited_to_another_database_is_not_counted_twice(block_database, chain):
    path = block_database("blk00001.db", [(1, DAY_ONE, 500)])
    chain([(1, "blk00000.db")])

    assert amounts_database.daily_totals(path) == []


def test_output_value_is_summed_per_utc_day(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, 500), (2, DAY_ONE, 300), (3, DAY_TWO, 900)])
    chain([(1, "blk00000.db"), (2, "blk00000.db"), (3, "blk00000.db")])

    assert amounts_database.daily_totals(path) == [("2020-09-13", 800), ("2020-09-14", 900)]


# --- updating ---------------------------------------------------------------


def test_a_new_database_is_processed_and_its_block_count_recorded(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    chain([(1, "blk00000.db")])

    result = amounts_database.update(verbose=False)

    assert result.processed == ["blk00000.db"]
    assert recorded_counts() == {"blk00000.db": 1}
    assert totals_by_day() == {"2020-09-13": 1.0}


def test_satoshi_become_btc_in_the_view(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 250_000_000)])
    chain([(1, "blk00000.db")])

    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 2.5}


def test_several_databases_are_summed_into_one_day(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    block_database("blk00001.db", [(2, DAY_ONE, 300_000_000)])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])

    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 4.0}


def test_an_unchanged_database_is_left_alone(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)

    result = amounts_database.update(verbose=False)

    assert result.processed == []
    assert result.skipped == ["blk00000.db"]
    assert result.unchanged == 1


def test_processing_again_replaces_rather_than_adds(block_database, chain):
    """The reason subtotals are kept per database instead of one running total."""
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)

    # The same database, now with a second block counted.
    chain([(1, "blk00000.db"), (9, "blk00000.db")])
    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 1.0}, "the first block is not counted twice"
    assert recorded_counts() == {"blk00000.db": 2}


def test_newly_settled_blocks_are_picked_up(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000), (2, DAY_TWO, 500_000_000)])
    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)
    assert totals_by_day() == {"2020-09-13": 1.0}

    chain([(1, "blk00000.db"), (2, "blk00000.db")])
    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 1.0, "2020-09-14": 5.0}


def test_a_block_that_left_the_main_chain_stops_being_counted(block_database, chain):
    """A reorganisation has to be able to take value away again."""
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000), (2, DAY_TWO, 500_000_000)])
    chain([(1, "blk00000.db"), (2, "blk00000.db")])
    amounts_database.update(verbose=False)
    assert totals_by_day() == {"2020-09-13": 1.0, "2020-09-14": 5.0}

    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 1.0}


def test_a_database_with_nothing_on_the_main_chain_is_recorded_as_empty(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    chain([(2, "blk00001.db")])

    amounts_database.update(verbose=False)

    assert subtotals() == []
    assert recorded_counts()["blk00000.db"] == 0


def test_only_block_databases_are_considered(block_database, chain, temporary_database_dir):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    chain([(1, "blk00000.db")])

    result = amounts_database.update(verbose=False)

    assert result.processed == ["blk00000.db"]
    assert "chain.db" not in result.processed + result.skipped
    assert "btc_amounts.db" not in result.processed + result.skipped


def test_the_drive_is_given_time_to_cool_only_for_real_work(monkeypatch, block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    block_database("blk00001.db", [(2, DAY_ONE, 100_000_000)])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])
    waits = []
    monkeypatch.setattr(thermal_guard, "wait_until_cool", lambda **_: waits.append(1))

    amounts_database.update(verbose=False)
    assert len(waits) == 2

    waits.clear()
    amounts_database.update(verbose=False)
    assert waits == [], "nothing to do means nothing to wait for"


def test_the_totals_database_is_left_read_only_after_an_update(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, 100_000_000)])
    chain([(1, "blk00000.db")])

    amounts_database.update(verbose=False)

    assert stat.S_IMODE(paths.amounts_db().stat().st_mode) == amounts_database.READ_ONLY_MODE


def test_nothing_is_written_when_the_drive_is_not_mounted(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_DATABASE_DIR"):
        amounts_database.update(verbose=False)
