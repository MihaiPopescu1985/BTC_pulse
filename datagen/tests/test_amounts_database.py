"""Tests for the per-day output totals database.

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


def test_the_schema_is_created():
    amounts_database.ensure_schema()

    connection = sqlite3.connect(f"file:{paths.amounts_db()}?mode=ro", uri=True)
    try:
        objects = dict(
            connection.execute("SELECT name, type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        )
    finally:
        connection.close()

    assert objects == {"db_days": "table", "db_progress": "table", "days": "view"}


def test_an_empty_file_left_behind_is_repaired():
    """The file used to be the only thing checked, so this was never fixed."""
    sqlite3.connect(paths.amounts_db()).close()
    assert paths.amounts_db().stat().st_size == 0

    amounts_database.ensure_schema()

    assert recorded_counts() == {}, "the tables are there and readable"


def test_creating_the_schema_twice_is_harmless():
    amounts_database.ensure_schema()
    amounts_database.ensure_schema()

    assert recorded_counts() == {}


def test_the_database_is_left_read_only():
    amounts_database.ensure_schema()

    assert stat.S_IMODE(paths.amounts_db().stat().st_mode) == databases.READ_ONLY_MODE


def test_the_superseded_format_is_refused():
    """Running totals cannot be split back into per-database subtotals."""
    connection = sqlite3.connect(paths.amounts_db())
    connection.executescript("CREATE TABLE days (date TEXT, amount REAL);")
    connection.close()

    with pytest.raises(RuntimeError, match="superseded format"):
        amounts_database.ensure_schema()


# --- what counts ------------------------------------------------------------


def test_only_main_chain_blocks_are_totalled(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, [500]), (2, DAY_ONE, [700])])
    chain([(1, "blk00000.db")])

    assert amounts_database.daily_totals(path) == [("2020-09-13", 500)]


def test_a_block_credited_to_another_database_is_not_counted_twice(block_database, chain):
    path = block_database("blk00001.db", [(1, DAY_ONE, [500])])
    chain([(1, "blk00000.db")])

    assert amounts_database.daily_totals(path) == []


def test_output_value_is_summed_per_utc_day(block_database, chain):
    path = block_database(
        "blk00000.db", [(1, DAY_ONE, [500]), (2, DAY_ONE, [300]), (3, DAY_TWO, [900])]
    )
    chain([(1, "blk00000.db"), (2, "blk00000.db"), (3, "blk00000.db")])

    assert amounts_database.daily_totals(path) == [("2020-09-13", 800), ("2020-09-14", 900)]


def test_every_output_of_every_transaction_is_totalled(block_database, chain):
    path = block_database("blk00000.db", [(1, DAY_ONE, [500, 300, 200])])
    chain([(1, "blk00000.db")])

    assert amounts_database.daily_totals(path) == [("2020-09-13", 1000)]


# --- updating ---------------------------------------------------------------


def test_a_new_database_is_processed_and_its_block_count_recorded(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db")])

    result = amounts_database.update(verbose=False)

    assert result.processed == ["blk00000.db"]
    assert recorded_counts() == {"blk00000.db": 1}
    assert totals_by_day() == {"2020-09-13": 1.0}


def test_satoshi_become_btc_in_the_view(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [250_000_000])])
    chain([(1, "blk00000.db")])

    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 2.5}


def test_several_databases_are_summed_into_one_day(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    block_database("blk00001.db", [(2, DAY_ONE, [300_000_000])])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])

    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 4.0}


def test_an_unchanged_database_is_left_alone(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)

    result = amounts_database.update(verbose=False)

    assert result.processed == []
    assert result.skipped == ["blk00000.db"]
    assert result.unchanged == 1


def test_processing_again_replaces_rather_than_adds(block_database, chain):
    """The reason subtotals are kept per database instead of one running total."""
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)

    # The same database, now with a second block counted.
    chain([(1, "blk00000.db"), (9, "blk00000.db")])
    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 1.0}, "the first block is not counted twice"
    assert recorded_counts() == {"blk00000.db": 2}


def test_newly_settled_blocks_are_picked_up(block_database, chain):
    block_database(
        "blk00000.db", [(1, DAY_ONE, [100_000_000]), (2, DAY_TWO, [500_000_000])]
    )
    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)
    assert totals_by_day() == {"2020-09-13": 1.0}

    chain([(1, "blk00000.db"), (2, "blk00000.db")])
    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 1.0, "2020-09-14": 5.0}


def test_a_block_that_left_the_main_chain_stops_being_counted(block_database, chain):
    """A reorganisation has to be able to take value away again."""
    block_database(
        "blk00000.db", [(1, DAY_ONE, [100_000_000]), (2, DAY_TWO, [500_000_000])]
    )
    chain([(1, "blk00000.db"), (2, "blk00000.db")])
    amounts_database.update(verbose=False)
    assert totals_by_day() == {"2020-09-13": 1.0, "2020-09-14": 5.0}

    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)

    assert totals_by_day() == {"2020-09-13": 1.0}


def test_a_database_with_nothing_on_the_main_chain_is_recorded_as_empty(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(2, "blk00001.db")])

    amounts_database.update(verbose=False)

    assert subtotals() == []
    assert recorded_counts()["blk00000.db"] == 0


def test_only_block_databases_are_considered(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db")])

    result = amounts_database.update(verbose=False)

    assert result.processed == ["blk00000.db"]
    assert "chain.db" not in result.processed + result.skipped
    assert "btc_amounts.db" not in result.processed + result.skipped


def test_the_drive_is_given_time_to_cool_only_for_real_work(
    monkeypatch, block_database, chain
):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    block_database("blk00001.db", [(2, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])
    waits = []
    monkeypatch.setattr(
        "datagen.thermal_guard.wait_until_cool", lambda **_: waits.append(1)
    )

    amounts_database.update(verbose=False)
    assert len(waits) == 2

    waits.clear()
    amounts_database.update(verbose=False)
    assert waits == [], "nothing to do means nothing to wait for"


def test_the_totals_database_is_left_read_only_after_an_update(block_database, chain):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db")])

    amounts_database.update(verbose=False)

    assert stat.S_IMODE(paths.amounts_db().stat().st_mode) == databases.READ_ONLY_MODE


def test_nothing_is_written_when_the_drive_is_not_mounted(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_DATABASE_DIR"):
        amounts_database.update(verbose=False)


def test_the_progress_lines_say_which_aggregation_is_speaking(
    block_database, chain, capsys
):
    """Both aggregations walk the same databases, so an unlabelled line reads as
    if one of them had started over from the beginning."""
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    block_database("blk00001.db", [(2, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])

    amounts_database.update(verbose=True)

    printed = capsys.readouterr().out
    assert f"{amounts_database.AGGREGATION} 1/2" in printed
    assert f"{amounts_database.AGGREGATION} 2/2" in printed
    assert tx_size_database.AGGREGATION not in printed


def test_the_counter_counts_only_what_is_left_to_do(block_database, chain, capsys):
    """A database already up to date is not in the total, or the count would
    never reach it."""
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db")])
    amounts_database.update(verbose=False)

    block_database("blk00001.db", [(2, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db"), (2, "blk00001.db")])
    amounts_database.update(verbose=True)

    printed = capsys.readouterr().out
    assert f"{amounts_database.AGGREGATION} 1/1" in printed
    assert "blk00001.db" in printed
    assert "blk00000.db" not in printed


def test_no_progress_is_printed_when_quiet(block_database, chain, capsys):
    block_database("blk00000.db", [(1, DAY_ONE, [100_000_000])])
    chain([(1, "blk00000.db")])

    amounts_database.update(verbose=False)

    assert capsys.readouterr().out == ""
