"""Tests for the database of bitcoin spent per day, by the day it was created.

Each test builds its own block databases and chain, so no real drive is read.
"""
from __future__ import annotations

import os
import sqlite3
import stat

import pytest

from datagen import coin_age_database, databases, paths
from datagen.block_database import MAX_SCRIPT_BYTES, SCHEMA

DAY = 86_400
START = 1_599_955_200  # midnight UTC, 2020-09-13
FIRST, SECOND, THIRD = "2020-09-13", "2020-09-14", "2020-09-15"

ZERO, ONE = "blk00000.db", "blk00001.db"

COIN = b"\x51"


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


@pytest.fixture
def write(temporary_database_dir):
    """Write a database from ``(height, undo, [(amount, height created), ...], [amount or output, ...])``."""
    def _write(name, blocks):
        path = temporary_database_dir / name
        path.unlink(missing_ok=True)
        connection = sqlite3.connect(path)
        for table in SCHEMA:
            connection.execute(table)
        for number, (height, undo, spent, made) in enumerate(blocks, start=1):
            connection.execute(
                "INSERT INTO block VALUES (?, ?, ?, ?, 1, 1, X'', ?)",
                (number, raw(height), raw(0), TIMES[height], undo),
            )
            connection.execute("INSERT INTO tx VALUES (?, ?, ?, 1, 4)", (number, number, raw(1_000 + height)))
            for position, output in enumerate(made):
                amount, script = output if isinstance(output, tuple) else (output, COIN)
                connection.execute("INSERT INTO out VALUES (?, ?, ?, ?)", (number, position, amount, script))
            connection.executemany(
                "INSERT INTO spent VALUES (?, ?, ?, 0, ?, X'51', ?, 0)",
                [(number, position, raw(position), amount, created)
                 for position, (amount, created) in enumerate(spent if undo else [])],
            )
        connection.commit()
        connection.close()
        os.chmod(path, 0o444)
        return path

    return _write


# Two blocks on the first day, one on each of the next two, and a fifth that
# states a time before midnight although it comes after the fourth.
TIMES = [START, START + 60, START + DAY, START + 2 * DAY, START + 2 * DAY - 1]


@pytest.fixture
def on_chain(temporary_database_dir):
    """Put the heights given on the main chain, credited to the databases given."""
    def _write(files, heights=range(len(TIMES))):
        paths.chain_db().unlink(missing_ok=True)
        connection = sqlite3.connect(paths.chain_db())
        connection.execute("CREATE TABLE block (hash BLOB, time INTEGER)")
        connection.execute("CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT)")
        for height in heights:
            connection.execute("INSERT INTO block VALUES (?, ?)", (raw(height), TIMES[height]))
            connection.execute(
                "INSERT INTO main_chain VALUES (?, ?, ?)",
                (height, raw(height), files.get(height, "elsewhere.db")),
            )
        connection.commit()
        connection.close()

    return _write


def read(query):
    connection = sqlite3.connect(f"file:{paths.coin_age_db()}?mode=ro", uri=True)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def created():
    return dict(read("SELECT date, satoshi FROM created"))


def spent():
    return {(day, made): satoshi for day, made, satoshi in read("SELECT * FROM spent")}


def update():
    return coin_age_database.update(verbose=False)


# --- what is kept -----------------------------------------------------------


def test_what_a_day_spent_is_kept_by_the_day_it_was_created(write, on_chain):
    """Blocks 0 and 1 are one day, so what was created in either is one figure."""
    write(ZERO, [(3, 1, [(10, 0), (20, 1), (5, 2), (7, 3)], [])])
    on_chain({3: ZERO})

    update()

    assert spent() == {(THIRD, FIRST): 30, (THIRD, SECOND): 5, (THIRD, THIRD): 7}


def test_what_is_left_of_a_day_is_what_it_created_less_what_was_spent_of_it(write, on_chain):
    write(ZERO, [(1, 1, [], [100]), (2, 1, [(40, 1)], [40]), (3, 1, [(25, 1)], [25])])
    on_chain({1: ZERO, 2: ZERO, 3: ZERO})

    update()

    left = created()
    for (_, made), satoshi in spent().items():
        left[made] -= satoshi
    assert left == {FIRST: 35, SECOND: 40, THIRD: 25}


def test_a_coin_spent_before_the_day_it_was_created_is_kept_as_stated(write, on_chain):
    write(ZERO, [(4, 1, [(10, 3)], [])])
    on_chain({4: ZERO})

    update()

    assert spent() == {(SECOND, THIRD): 10}


@pytest.mark.parametrize(
    "script, value",
    [(None, 0), (b"", 9), (COIN * MAX_SCRIPT_BYTES, 9), (COIN * (MAX_SCRIPT_BYTES + 1), 0)],
    ids=["data only", "empty", "longest", "too long"],
)
def test_bitcoin_nobody_can_spend_is_not_created(write, on_chain, script, value):
    write(ZERO, [(1, 1, [], [100, (9, script)])])
    on_chain({1: ZERO})

    update()

    assert created() == {FIRST: 100 + value}


def test_the_genesis_block_creates_nothing_and_is_not_waited_for(write, on_chain):
    write(ZERO, [(0, 0, [], [50])])
    on_chain({0: ZERO})

    update()

    assert (created(), spent()) == ({FIRST: 0}, {})
    assert update().processed == []


def test_only_main_chain_blocks_credited_to_this_database_count(write, on_chain):
    write(ONE, [(1, 1, [], [1]), (2, 1, [(5, 1)], [2]), (3, 1, [(6, 1)], [3])])
    on_chain({2: ONE}, heights=range(3))  # block 1 is credited elsewhere, block 3 is stale

    update()

    assert (created(), spent()) == ({SECOND: 2}, {(SECOND, FIRST): 5})


def test_a_missing_height_is_refused_rather_than_read_as_another_day(write, on_chain):
    write(ZERO, [(3, 1, [(10, 0)], [])])
    on_chain({3: ZERO}, heights=[0, 2, 3])

    with pytest.raises(RuntimeError, match="every height"):
        update()


# --- updating ---------------------------------------------------------------


def test_a_day_in_two_databases_is_added_up(write, on_chain):
    write(ZERO, [(2, 1, [(10, 0)], [4])])
    write(ONE, [(4, 1, [(20, 1), (3, 2)], [5])])
    on_chain({2: ZERO, 4: ONE})

    update()

    assert created() == {SECOND: 9}
    assert spent() == {(SECOND, FIRST): 30, (SECOND, SECOND): 3}


def test_a_database_that_has_not_changed_is_left_alone(write, on_chain, monkeypatch):
    write(ZERO, [(1, 1, [], [1])])
    on_chain({1: ZERO})
    assert update().processed == [ZERO]
    monkeypatch.setattr(coin_age_database, "day_of_height", lambda: pytest.fail("nothing to do"))

    again = update()

    assert (again.processed, again.skipped, again.unchanged) == ([], [ZERO], 1)


def test_processing_again_replaces_rather_than_adds(write, on_chain):
    write(ZERO, [(2, 1, [(10, 0)], [4]), (3, 1, [(20, 0)], [5])])
    on_chain({2: ZERO}, heights=range(3))
    update()
    on_chain({2: ZERO, 3: ZERO})
    update()
    assert created() == {SECOND: 4, THIRD: 5}
    assert spent() == {(SECOND, FIRST): 10, (THIRD, FIRST): 20}

    on_chain({2: ZERO}, heights=range(3))
    update()
    assert (created(), spent()) == ({SECOND: 4}, {(SECOND, FIRST): 10})
    assert read("SELECT count(*) FROM db_spent") == [(1,)]


def test_a_block_whose_coins_are_not_known_is_waited_for(write, on_chain):
    """Counting what it created and not what it spent would make bitcoin out of nothing."""
    write(ZERO, [(1, 1, [], [9]), (2, 0, [(5, 1)], [5])])
    on_chain({1: ZERO, 2: ZERO})

    update()
    assert (created(), spent()) == ({FIRST: 9}, {})
    assert update().processed == [ZERO], "still not finished"

    write(ZERO, [(1, 1, [], [9]), (2, 1, [(5, 1)], [5])])
    update()
    assert (created(), spent()) == ({FIRST: 9, SECOND: 5}, {(SECOND, FIRST): 5})
    assert update().processed == []


def test_a_failure_leaves_what_was_there(write, on_chain, monkeypatch):
    write(ZERO, [(2, 1, [(10, 0)], [4]), (3, 1, [], [5])])
    on_chain({2: ZERO}, heights=range(3))
    update()
    on_chain({2: ZERO, 3: ZERO})

    # A value that cannot be stored stops the work after the old rows are gone.
    broken = coin_age_database.CoinAge(2, {FIRST: coin_age_database.DayValue(1, {1: None})})
    with monkeypatch.context() as patched:
        patched.setattr(coin_age_database, "daily_values", lambda *_: broken)
        with pytest.raises(sqlite3.IntegrityError):
            update()

    assert (created(), spent()) == ({SECOND: 4}, {(SECOND, FIRST): 10})
    assert update().processed == [ZERO], "and it is still to be done"


def test_the_database_is_left_read_only(write, on_chain):
    write(ZERO, [(1, 1, [], [1])])
    on_chain({1: ZERO})

    update()

    assert stat.S_IMODE(paths.coin_age_db().stat().st_mode) == databases.READ_ONLY_MODE


def test_the_drive_is_given_time_to_cool_only_for_real_work(write, on_chain, monkeypatch):
    write(ZERO, [(1, 1, [], [1])])
    on_chain({1: ZERO})
    waits = []
    monkeypatch.setattr("datagen.thermal_guard.wait_until_cool", lambda **_: waits.append(1))

    update()
    update()

    assert waits == [1]


def test_a_drive_that_is_not_mounted_is_named(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_DATABASE_DIR"):
        update()


def test_the_progress_lines_say_which_aggregation_is_speaking(write, on_chain, capsys):
    write(ZERO, [(1, 1, [], [1])])
    on_chain({1: ZERO})

    coin_age_database.update(verbose=True)
    assert f"{coin_age_database.AGGREGATION} 1/1" in capsys.readouterr().out

    update()
    assert capsys.readouterr().out == ""
