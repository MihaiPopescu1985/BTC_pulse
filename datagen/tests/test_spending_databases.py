"""Tests for bringing the databases made from spent coins up to date together.

What each of them holds is tested where it lives. Here it is which block
databases are read, for whom, and what survives a run that stops.
"""
from __future__ import annotations

import sqlite3
import stat

import pytest

from datagen import (
    coin_age_database,
    coins_database,
    databases,
    fees_database,
    paths,
    spending_databases,
)
from datagen.block_database import SCHEMA

DAY = 86_400
START = 1_599_955_200  # midnight UTC, 2020-09-13
NAMES = [f"blk{number:05d}.db" for number in range(5)]


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


@pytest.fixture
def stored(temporary_database_dir):
    """Five databases of one block each, a day apart.

    Block n creates 1000 satoshi and spends a coin of 100 from the block before
    into one of 90. Block 0 is the genesis block.
    """
    chain = sqlite3.connect(paths.chain_db())
    chain.execute("CREATE TABLE block (hash BLOB, time INTEGER)")
    chain.execute("CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT)")
    for height, name in enumerate(NAMES):
        time = START + height * DAY
        chain.execute("INSERT INTO block VALUES (?, ?)", (raw(height), time))
        chain.execute("INSERT INTO main_chain VALUES (?, ?, ?)", (height, raw(height), name))
        connection = sqlite3.connect(temporary_database_dir / name)
        for table in SCHEMA:
            connection.execute(table)
        connection.execute("INSERT INTO block VALUES (1, ?, ?, ?, 1, 1, X'', ?)",
                           (raw(height), raw(0), time, height > 0))
        connection.execute("INSERT INTO tx VALUES (1, 1, ?, 1, 400)", (raw(100 + height),))
        connection.execute("INSERT INTO out VALUES (1, 0, 1000, X'51')")
        if height:
            connection.execute("INSERT INTO tx VALUES (2, 1, ?, 1, 400)", (raw(200 + height),))
            connection.execute("INSERT INTO out VALUES (2, 0, 90, X'51')")
            connection.execute("INSERT INTO spent VALUES (2, 0, ?, 0, 100, X'51', ?, 0)",
                               (raw(100 + height - 1), height - 1))
        connection.commit()
        connection.close()
    chain.commit()
    chain.close()
    return temporary_database_dir


def update(*aggregations, **options):
    options.setdefault("verbose", False)
    return spending_databases.update(aggregations or spending_databases.AGGREGATIONS, **options)


def contents():
    """Everything the three databases say, without the row numbers they say it by."""
    queries = {
        paths.fees_db(): ["SELECT * FROM days"],
        paths.coins_db(): ["SELECT * FROM days"],
        paths.coin_age_db(): ["SELECT * FROM created", "SELECT * FROM spent"],
    }
    found = []
    for database, wanted in queries.items():
        connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
        for query in (*wanted, "SELECT * FROM db_progress"):
            found.append(sorted(connection.execute(query).fetchall()))
        connection.close()
    return found


def drop_last_block():
    chain = sqlite3.connect(paths.chain_db())
    chain.execute("DELETE FROM main_chain WHERE height = 4")
    chain.commit()
    chain.close()


# --- what is read -----------------------------------------------------------


def test_every_aggregation_is_brought_up_to_date(stored):
    assert update() == (NAMES, [])

    fees, _, coins, _, created, spent, progress = contents()
    assert fees == [("2020-09-13", 0, None), *((f"2020-09-{day}", 10, 100.0) for day in range(14, 18))]
    assert coins == [("2020-09-13", 0, 0), *((f"2020-09-{day}", 2, 1) for day in range(14, 18))]
    assert created == [("2020-09-13", 0), *((f"2020-09-{day}", 1090) for day in range(14, 18))]
    assert spent == [(f"2020-09-{day}", f"2020-09-{day - 1}", 100) for day in range(14, 18)]
    assert progress == [(name, 1) for name in NAMES]


def test_several_at_once_give_the_same_answer(stored):
    update()
    alone = contents()
    for database in (paths.fees_db(), paths.coins_db(), paths.coin_age_db()):
        database.unlink()

    done = update(at_once=3)

    assert sorted(done.processed) == NAMES
    assert contents() == alone


def test_nothing_is_read_twice(stored):
    update()

    assert update() == ([], NAMES)


def test_a_database_is_read_only_for_the_aggregations_that_need_it(stored, monkeypatch):
    update(fees_database)
    for name in ("read", "store"):
        monkeypatch.setattr(fees_database, name, lambda *_: pytest.fail("the fees are done"))

    assert update() == (NAMES, [])


def test_only_a_database_that_changed_is_read_again(stored):
    update()
    drop_last_block()

    assert update() == ([NAMES[4]], NAMES[:4])
    assert contents()[0][-1][0] == "2020-09-16"


def test_the_days_of_the_chain_are_not_worked_out_for_nothing(stored, monkeypatch):
    update()
    monkeypatch.setattr(coin_age_database, "day_of_height", lambda: pytest.fail("nothing to do"))

    update()


# --- stopping ---------------------------------------------------------------


@pytest.mark.parametrize("stop", [KeyboardInterrupt, RuntimeError])
def test_a_run_that_stops_goes_on_where_it_was(stored, monkeypatch, stop):
    update()
    whole = contents()
    for database in (paths.fees_db(), paths.coins_db(), paths.coin_age_db()):
        database.unlink()

    # Stops between two aggregations of the third database: the fees have it.
    real = coins_database.store

    def stopping(connection, db_file, result):
        if db_file == NAMES[2]:
            raise stop("stopped")
        real(connection, db_file, result)

    with monkeypatch.context() as patched:
        patched.setattr(coins_database, "store", stopping)
        with pytest.raises(stop):
            update()

    assert update() == (NAMES[2:], NAMES[:2])
    assert contents() == whole


def test_a_chain_that_changed_during_the_run_stops_it(stored, monkeypatch):
    """The read that was under way is not stored: it may have seen half of each."""
    real = fees_database.read

    def changing(database, days):
        if database.name == NAMES[2]:
            drop_last_block()
        return real(database, days)

    monkeypatch.setattr(fees_database, "read", changing)
    with pytest.raises(RuntimeError, match="changed during the run"):
        update()

    connection = sqlite3.connect(f"file:{paths.fees_db()}?mode=ro", uri=True)
    assert connection.execute("SELECT db_file FROM db_progress ORDER BY 1").fetchall() == [
        (NAMES[0],), (NAMES[1],)
    ]
    connection.close()


def test_a_failure_in_another_process_is_raised_here(stored):
    broken = stored / NAMES[3]
    broken.write_bytes(b"not a database, and long enough to be looked at" * 100)

    with pytest.raises(sqlite3.DatabaseError):
        update(at_once=2)


# --- the rest ---------------------------------------------------------------


def test_the_databases_are_left_read_only(stored):
    update()

    for database in (paths.fees_db(), paths.coins_db(), paths.coin_age_db()):
        assert stat.S_IMODE(database.stat().st_mode) == databases.READ_ONLY_MODE


@pytest.mark.parametrize("at_once", [1, 2])
def test_the_drive_is_given_time_to_cool_before_each_database(stored, monkeypatch, at_once):
    waits = []
    monkeypatch.setattr("datagen.thermal_guard.wait_until_cool", lambda **_: waits.append(1))

    update(at_once=at_once)
    update(at_once=at_once)

    assert len(waits) == len(NAMES), "and not at all when there is nothing to do"


def test_a_drive_that_is_not_mounted_is_named(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_DATABASE_DIR"):
        update()


def test_none_at_once_is_refused(stored):
    with pytest.raises(ValueError, match="one database or more"):
        update(at_once=0)


# --- the command line -------------------------------------------------------


def test_the_command_says_how_far_it_is(stored, capsys):
    assert spending_databases.main(["--at-once", "2"]) == 0

    printed = capsys.readouterr().out
    assert "5/5: blk0000" in printed
    assert "up to date: 5 databases read, 0 already done" in printed


def test_quiet_says_nothing(stored, capsys):
    assert spending_databases.main(["--quiet"]) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("problem, status", [(KeyboardInterrupt(), 130), (RuntimeError("why"), 1)])
def test_a_command_that_stops_says_so(monkeypatch, capsys, problem, status):
    def stop(**_):
        raise problem

    monkeypatch.setattr(spending_databases, "update", stop)

    assert spending_databases.main([]) == status
    assert ("goes on from here" if status == 130 else "why") in capsys.readouterr().err
