"""Tests for the per-day transaction-count database.

Each test builds its own block databases and chain, so no real drive is read.
"""
from __future__ import annotations

import sqlite3
import stat

import pytest

from datagen import amounts_database, databases, paths, tx_size_database

pytestmark = pytest.mark.usefixtures("temporary_database_dir")

DAY_ONE = 1_600_000_000       # 2020-09-13 UTC
DAY_TWO = DAY_ONE + 86_400    # 2020-09-14 UTC

TINY = 50_000                 # 0-0.001 BTC
SMALL = 5_000_000             # 0.01-0.1 BTC
ONE_BTC = 100_000_000         # 1-10 BTC
HUGE = 500_000_000_000        # 1000+ BTC


def counts_by_day():
    connection = sqlite3.connect(f"file:{paths.tx_size_db()}?mode=ro", uri=True)
    try:
        return connection.execute(
            "SELECT date, bucket, transactions FROM days ORDER BY date, bucket"
        ).fetchall()
    finally:
        connection.close()


def subtotals():
    connection = sqlite3.connect(f"file:{paths.tx_size_db()}?mode=ro", uri=True)
    try:
        return connection.execute(
            "SELECT db_file, date, bucket, transactions FROM db_days ORDER BY db_file, date, bucket"
        ).fetchall()
    finally:
        connection.close()


def recorded_counts():
    connection = sqlite3.connect(f"file:{paths.tx_size_db()}?mode=ro", uri=True)
    try:
        return dict(connection.execute("SELECT db_file, main_blocks FROM db_progress"))
    finally:
        connection.close()


# --- the schema -------------------------------------------------------------


def test_the_schema_is_created():
    tx_size_database.ensure_schema()

    connection = sqlite3.connect(f"file:{paths.tx_size_db()}?mode=ro", uri=True)
    try:
        objects = dict(
            connection.execute(
                "SELECT name, type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
            )
        )
    finally:
        connection.close()

    assert objects == {"db_days": "table", "db_progress": "table", "days": "view"}


def test_an_empty_file_left_behind_is_repaired():
    sqlite3.connect(paths.tx_size_db()).close()
    assert paths.tx_size_db().stat().st_size == 0

    tx_size_database.ensure_schema()

    assert recorded_counts() == {}, "the tables are there and readable"


def test_creating_the_schema_twice_is_harmless():
    tx_size_database.ensure_schema()
    tx_size_database.ensure_schema()

    assert recorded_counts() == {}


def test_the_database_is_left_read_only():
    tx_size_database.ensure_schema()

    assert stat.S_IMODE(paths.tx_size_db().stat().st_mode) == databases.READ_ONLY_MODE


def test_a_days_table_where_a_view_belongs_is_refused():
    connection = sqlite3.connect(paths.tx_size_db())
    connection.executescript("CREATE TABLE days (date TEXT, bucket TEXT);")
    connection.close()

    with pytest.raises(RuntimeError, match="rather than a view"):
        tx_size_database.ensure_schema()


# --- what counts ------------------------------------------------------------


def test_a_transaction_is_counted_under_the_band_of_its_total(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, [TINY, SMALL, HUGE])])
    chain([(1, "blk00000.db")])

    assert tx_size_database.daily_counts(path) == [
        ("2020-09-13", "0-0.001 BTC", 1),
        ("2020-09-13", "0.01-0.1 BTC", 1),
        ("2020-09-13", "1000+ BTC", 1),
    ]


def test_bands_a_day_has_no_transactions_in_are_not_stored(block_database, chain):
    """Every transaction is in exactly one band, so a missing row means zero."""
    path = block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])

    assert tx_size_database.daily_counts(path) == [("2020-09-13", "1-10 BTC", 1)]


def test_the_lower_bound_is_included_and_the_upper_excluded(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, [100_000_000, 99_999_999])])
    chain([(1, "blk00000.db")])

    assert tx_size_database.daily_counts(path) == [
        ("2020-09-13", "0.1-1 BTC", 1),
        ("2020-09-13", "1-10 BTC", 1),
    ]


def test_transactions_of_the_same_band_are_counted_together(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC, ONE_BTC, ONE_BTC])])
    chain([(1, "blk00000.db")])

    assert tx_size_database.daily_counts(path) == [("2020-09-13", "1-10 BTC", 3)]


def test_transactions_are_counted_on_the_day_of_their_block(block_database, chain):
    path = block_database(
        "blk00000.db", [(1, DAY_ONE, [ONE_BTC]), (2, DAY_TWO, [ONE_BTC, TINY])]
    )
    chain([(1, "blk00000.db"), (2, "blk00000.db")])

    assert tx_size_database.daily_counts(path) == [
        ("2020-09-13", "1-10 BTC", 1),
        ("2020-09-14", "0-0.001 BTC", 1),
        ("2020-09-14", "1-10 BTC", 1),
    ]


def test_only_main_chain_transactions_are_counted(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC]), (2, DAY_ONE, [TINY])])
    chain([(1, "blk00000.db")])

    assert tx_size_database.daily_counts(path) == [("2020-09-13", "1-10 BTC", 1)]


def test_a_block_credited_to_another_database_is_not_counted_twice(block_database, chain):
    path = block_database("blk00001.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])

    assert tx_size_database.daily_counts(path) == []


# --- updating ---------------------------------------------------------------


def test_a_new_database_is_processed_and_its_block_count_recorded(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])

    result = tx_size_database.update(verbose=False)

    assert result.processed == ["blk00000.db"]
    assert recorded_counts() == {"blk00000.db": 1}
    assert counts_by_day() == [("2020-09-13", "1-10 BTC", 1)]


def test_several_databases_are_summed_into_one_day(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    block_database("blk00001.db", [(2, DAY_ONE, [ONE_BTC, TINY])])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])

    tx_size_database.update(verbose=False)

    assert counts_by_day() == [
        ("2020-09-13", "0-0.001 BTC", 1),
        ("2020-09-13", "1-10 BTC", 2),
    ]


def test_an_unchanged_database_is_left_alone(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])
    tx_size_database.update(verbose=False)

    result = tx_size_database.update(verbose=False)

    assert result.processed == []
    assert result.skipped == ["blk00000.db"]
    assert result.unchanged == 1


def test_processing_again_replaces_rather_than_adds(block_database, chain):
    """The reason subtotals are kept per database instead of one running count."""
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])
    tx_size_database.update(verbose=False)

    chain([(1, "blk00000.db"), (9, "blk00000.db")])
    tx_size_database.update(verbose=False)

    assert counts_by_day() == [("2020-09-13", "1-10 BTC", 1)], "not counted twice"
    assert recorded_counts() == {"blk00000.db": 2}


def test_newly_settled_blocks_are_picked_up(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC]), (2, DAY_TWO, [TINY])])
    chain([(1, "blk00000.db")])
    tx_size_database.update(verbose=False)
    assert counts_by_day() == [("2020-09-13", "1-10 BTC", 1)]

    chain([(1, "blk00000.db"), (2, "blk00000.db")])
    tx_size_database.update(verbose=False)

    assert counts_by_day() == [
        ("2020-09-13", "1-10 BTC", 1),
        ("2020-09-14", "0-0.001 BTC", 1),
    ]


def test_a_block_that_left_the_main_chain_stops_being_counted(block_database, chain):
    """A reorganisation has to be able to take counts away again."""
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC]), (2, DAY_TWO, [TINY])])
    chain([(1, "blk00000.db"), (2, "blk00000.db")])
    tx_size_database.update(verbose=False)

    chain([(1, "blk00000.db")])
    tx_size_database.update(verbose=False)

    assert counts_by_day() == [("2020-09-13", "1-10 BTC", 1)]


def test_a_database_with_nothing_on_the_main_chain_is_recorded_as_empty(
    block_database, chain
):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(2, "blk00001.db")])

    tx_size_database.update(verbose=False)

    assert subtotals() == []
    assert recorded_counts()["blk00000.db"] == 0


def test_the_drive_is_given_time_to_cool_only_for_real_work(
    monkeypatch, block_database, chain
):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    block_database("blk00001.db", [(2, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])
    waits = []
    monkeypatch.setattr(
        "datagen.thermal_guard.wait_until_cool", lambda **_: waits.append(1)
    )

    tx_size_database.update(verbose=False)
    assert len(waits) == 2

    waits.clear()
    tx_size_database.update(verbose=False)
    assert waits == [], "nothing to do means nothing to wait for"


def test_the_counts_database_is_left_read_only_after_an_update(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])

    tx_size_database.update(verbose=False)

    assert stat.S_IMODE(paths.tx_size_db().stat().st_mode) == databases.READ_ONLY_MODE


def test_the_two_aggregations_keep_separate_databases(block_database, chain):
    """One must not be able to overwrite the other's progress."""
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])

    tx_size_database.update(verbose=False)

    assert paths.tx_size_db() != paths.amounts_db()
    assert not paths.amounts_db().exists()


def test_nothing_is_written_when_the_drive_is_not_mounted(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_DATABASE_DIR"):
        tx_size_database.update(verbose=False)


def test_the_progress_lines_say_which_aggregation_is_speaking(
    block_database, chain, capsys
):
    """Both aggregations walk the same databases, so an unlabelled line reads as
    if one of them had started over from the beginning."""
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    block_database("blk00001.db", [(2, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])

    tx_size_database.update(verbose=True)

    printed = capsys.readouterr().out
    assert f"{tx_size_database.AGGREGATION} 1/2" in printed
    assert f"{tx_size_database.AGGREGATION} 2/2" in printed
    assert amounts_database.AGGREGATION not in printed


def test_the_two_aggregations_are_named_apart():
    assert tx_size_database.AGGREGATION != amounts_database.AGGREGATION


def test_no_progress_is_printed_when_quiet(block_database, chain, capsys):
    block_database("blk00000.db", [(1, DAY_ONE, [ONE_BTC])])
    chain([(1, "blk00000.db")])

    tx_size_database.update(verbose=False)

    assert capsys.readouterr().out == ""
