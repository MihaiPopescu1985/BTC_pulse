"""Tests for the database of coins created and spent per day.

Each test builds its own block databases and chain, so no real drive is read.
"""
from __future__ import annotations

import os
import sqlite3
import stat

import pytest

from datagen import coins_database, databases, paths
from datagen.block_database import MAX_SCRIPT_BYTES, SCHEMA
from datagen.coins_database import DayCoins

DAY_ONE = 1_600_000_000       # 2020-09-13 UTC
DAY_TWO = DAY_ONE + 86_400    # 2020-09-14 UTC
FIRST, SECOND = "2020-09-13", "2020-09-14"

ZERO, ONE = "blk00000.db", "blk00001.db"

COIN = b"\x51"


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


@pytest.fixture
def write(temporary_database_dir):
    """Write a database from ``(block number, time, undo, [(coins spent, scripts made), ...])``.

    Every block also gets its reward, which spends nothing and makes one coin.
    """
    def _write(name, blocks):
        path = temporary_database_dir / name
        path.unlink(missing_ok=True)
        connection = sqlite3.connect(path)
        for table in SCHEMA:
            connection.execute(table)
        tx_id = 0
        for number, when, undo, payments in blocks:
            block_id = connection.execute(
                "INSERT INTO block (hash, prev_hash, time, bits, size, coinbase, undo) "
                "VALUES (?, ?, ?, 1, 1, X'', ?)", (raw(number), raw(0), when, undo),
            ).lastrowid
            for spent, scripts in [(0, [COIN]), *payments]:
                tx_id += 1
                connection.execute(
                    "INSERT INTO tx VALUES (?, ?, ?, 1, 4)",
                    (tx_id, block_id, raw(1_000 * number + tx_id)),
                )
                connection.executemany(
                    "INSERT INTO out VALUES (?, ?, 0, ?)",
                    [(tx_id, position, script) for position, script in enumerate(scripts)],
                )
                connection.executemany(
                    "INSERT INTO spent VALUES (?, ?, ?, 0, 1, X'51', 1, 0)",
                    [(tx_id, position, raw(position)) for position in range(spent if undo else 0)],
                )
        connection.commit()
        connection.close()
        os.chmod(path, 0o444)
        return path

    return _write


@pytest.fixture
def on_chain(chain):
    """Put blocks on the main chain, above a genesis block that no test stores."""
    return lambda *entries: chain([(999, "elsewhere.db"), *entries])


def days():
    connection = sqlite3.connect(f"file:{paths.coins_db()}?mode=ro", uri=True)
    try:
        return {day: counts for day, *counts in connection.execute("SELECT * FROM days")}
    finally:
        connection.close()


def update():
    return coins_database.update(verbose=False)


# --- what counts ------------------------------------------------------------


def test_every_coin_on_both_sides_is_counted(write, on_chain):
    path = write(ZERO, [(1, DAY_ONE, 1, [(3, [COIN, COIN]), (1, [COIN])])])
    on_chain((1, ZERO))

    # The reward is the fourth coin created.
    assert coins_database.daily_coins(path) == (1, {FIRST: DayCoins(created=4, spent=4)})


@pytest.mark.parametrize(
    "script, created",
    [(None, 0), (b"", 1), (b"\x51" * MAX_SCRIPT_BYTES, 1), (b"\x51" * (MAX_SCRIPT_BYTES + 1), 0)],
    ids=["data only", "empty", "longest", "too long"],
)
def test_an_output_nobody_can_spend_is_not_a_coin(write, on_chain, script, created):
    path = write(ZERO, [(1, DAY_ONE, 1, [(1, [script])])])
    on_chain((1, ZERO))

    assert coins_database.daily_coins(path).days == {FIRST: DayCoins(1 + created, 1)}


def test_the_genesis_block_makes_no_coin_and_is_not_waited_for(write, chain):
    write(ZERO, [(1, DAY_ONE, 0, [])])
    chain([(1, ZERO)])

    update()

    assert days() == {FIRST: [0, 0]}
    assert update().processed == []


def test_only_main_chain_blocks_credited_to_this_database_count(write, on_chain):
    path = write(ONE, [(number, DAY_ONE, 1, [(number, [])]) for number in (1, 2, 3)])
    on_chain((1, ZERO), (2, ONE))

    assert coins_database.daily_coins(path) == (1, {FIRST: DayCoins(1, 2)})


# --- updating ---------------------------------------------------------------


def test_a_day_in_two_databases_is_added_up(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [(2, [COIN])]), (2, DAY_TWO, 1, [])])
    write(ONE, [(3, DAY_ONE, 1, [(5, [COIN, COIN])])])
    on_chain((1, ZERO), (2, ZERO), (3, ONE))

    update()

    assert days() == {FIRST: [5, 7], SECOND: [1, 0]}


def test_a_database_that_has_not_changed_is_left_alone(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [])])
    on_chain((1, ZERO))
    assert update().processed == [ZERO]

    again = update()

    assert (again.processed, again.skipped, again.unchanged) == ([], [ZERO], 1)


def test_processing_again_replaces_rather_than_adds(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [(1, [COIN])]), (2, DAY_TWO, 1, [(4, [COIN])])])
    on_chain((1, ZERO))
    update()
    on_chain((1, ZERO), (2, ZERO))
    update()
    assert days() == {FIRST: [2, 1], SECOND: [2, 4]}

    on_chain((1, ZERO))
    update()
    assert days() == {FIRST: [2, 1]}, "a block that left the chain takes its day away"


def test_a_block_whose_coins_are_not_known_is_waited_for(write, on_chain):
    """Counting what it created and not what it spent would look like splitting."""
    late = [(4, [COIN])]
    write(ZERO, [(1, DAY_ONE, 1, []), (2, DAY_TWO, 0, late)])
    on_chain((1, ZERO), (2, ZERO))

    update()
    assert days() == {FIRST: [1, 0]}
    assert update().processed == [ZERO], "still not finished"

    write(ZERO, [(1, DAY_ONE, 1, []), (2, DAY_TWO, 1, late)])
    update()
    assert days() == {FIRST: [1, 0], SECOND: [2, 4]}
    assert update().processed == []


def test_a_failure_leaves_what_was_there(write, on_chain, monkeypatch):
    write(ZERO, [(1, DAY_ONE, 1, []), (2, DAY_TWO, 1, [])])
    on_chain((1, ZERO))
    update()
    on_chain((1, ZERO), (2, ZERO))

    # A count that cannot be stored stops the work after the old rows are gone.
    broken = coins_database.Coins(2, {FIRST: DayCoins(1, None)})
    with monkeypatch.context() as patched:
        patched.setattr(coins_database, "daily_coins", lambda _: broken)
        with pytest.raises(sqlite3.IntegrityError):
            update()

    assert days() == {FIRST: [1, 0]}
    assert update().processed == [ZERO], "and it is still to be done"


def test_the_database_is_left_read_only(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [])])
    on_chain((1, ZERO))

    update()

    assert stat.S_IMODE(paths.coins_db().stat().st_mode) == databases.READ_ONLY_MODE


def test_the_drive_is_given_time_to_cool_only_for_real_work(write, on_chain, monkeypatch):
    write(ZERO, [(1, DAY_ONE, 1, [])])
    on_chain((1, ZERO))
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
    write(ZERO, [(1, DAY_ONE, 1, [])])
    on_chain((1, ZERO))

    coins_database.update(verbose=True)
    assert f"{coins_database.AGGREGATION} 1/1" in capsys.readouterr().out

    update()
    assert capsys.readouterr().out == ""
