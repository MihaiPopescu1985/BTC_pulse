"""Tests for the per-day fees database.

Each test builds its own block databases and chain, so no real drive is read.
"""
from __future__ import annotations

import os
import sqlite3
import stat
import statistics

import pytest

from datagen import databases, fees_database, paths
from datagen.block_database import SCHEMA
from datagen.fees_database import DayFees

DAY_ONE = 1_600_000_000       # 2020-09-13 UTC
DAY_TWO = DAY_ONE + 86_400    # 2020-09-14 UTC
FIRST, SECOND = "2020-09-13", "2020-09-14"

ZERO, ONE = "blk00000.db", "blk00001.db"


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


@pytest.fixture
def write(temporary_database_dir):
    """Write a database from ``(block number, time, undo, [(fee, weight), ...])``.

    Every block also gets its reward, and every payment spends two coins and
    makes two, so neither side is read right by looking at one row.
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
            for payment in [None, *payments]:
                tx_id += 1
                weight = payment[1] if payment else 400
                connection.execute(
                    "INSERT INTO tx VALUES (?, ?, ?, 1, ?)",
                    (tx_id, block_id, raw(1_000 * number + tx_id), weight),
                )
                connection.executemany(
                    "INSERT INTO out VALUES (?, ?, 5000, X'51')", [(tx_id, 0), (tx_id, 1)]
                )
                if payment and undo:
                    connection.executemany(
                        "INSERT INTO spent VALUES (?, ?, ?, 0, ?, X'51', 1, 0)",
                        [(tx_id, 0, raw(1), 4_000), (tx_id, 1, raw(2), 6_000 + payment[0])],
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


def read(query):
    connection = sqlite3.connect(f"file:{paths.fees_db()}?mode=ro", uri=True)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def days():
    return {day: (satoshi, rate) for day, satoshi, rate in read("SELECT * FROM days")}


def update():
    return fees_database.update(verbose=False)


# --- one database -----------------------------------------------------------


def test_a_fee_is_what_was_spent_less_what_was_created(write, on_chain):
    path = write(ZERO, [(1, DAY_ONE, 1, [(700, 400), (300, 400)])])
    on_chain((1, ZERO))

    # 400 weight units are 100 virtual bytes: 7 and 3 satoshi for each.
    assert fees_database.daily_fees(path) == (1, {FIRST: DayFees(1_000, {7_000: 1, 3_000: 1})})


def test_a_virtual_byte_that_is_begun_is_paid_for(write, on_chain):
    path = write(ZERO, [(1, DAY_ONE, 1, [(1_000, 397)])])
    on_chain((1, ZERO))

    assert fees_database.daily_fees(path).days[FIRST].rates == {10_000: 1}


def test_a_payment_without_a_fee_is_counted(write, on_chain):
    path = write(ZERO, [(1, DAY_ONE, 1, [(0, 400)])])
    on_chain((1, ZERO))

    assert fees_database.daily_fees(path).days == {FIRST: DayFees(0, {0: 1})}


def test_a_day_of_rewards_alone_paid_nothing_and_has_no_rate(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [])])
    on_chain((1, ZERO))

    update()

    assert days() == {FIRST: (0, None)}


def test_only_main_chain_blocks_credited_to_this_database_count(write, on_chain):
    path = write(ONE, [(number, DAY_ONE, 1, [(number * 100, 400)]) for number in (1, 2, 3)])
    on_chain((1, ZERO), (2, ONE))

    assert fees_database.daily_fees(path) == (1, {FIRST: DayFees(200, {2_000: 1})})


def test_blocks_are_filed_by_their_utc_day(write, on_chain):
    path = write(ZERO, [(1, DAY_ONE, 1, [(100, 400)]), (2, DAY_TWO, 1, [(200, 400)])])
    on_chain((1, ZERO), (2, ZERO))

    found = fees_database.daily_fees(path).days
    assert {day: paid.satoshi for day, paid in found.items()} == {FIRST: 100, SECOND: 200}


# --- rates ------------------------------------------------------------------


@pytest.mark.parametrize(
    "rate, kept",
    [(0, 0), (7, 7), (999, 999), (1_004, 1_000), (1_005, 1_010), (12_345, 12_300), (99_950, 100_000)],
)
def test_a_rate_keeps_three_digits(rate, kept):
    assert fees_database.rounded(rate) == kept


@pytest.mark.parametrize(
    "rates", [[(5, 1)], [(1, 1), (9, 1)], [(1, 3), (9, 1)], [(1, 2), (4, 2)], [(0, 1), (2, 1), (8, 5)]]
)
def test_the_median_is_the_one_of_every_transaction_written_out(rates):
    written_out = [rate for rate, transactions in rates for _ in range(transactions)]

    assert fees_database.median(rates) == statistics.median(written_out)


def test_no_transactions_have_no_median():
    assert fees_database.median([]) is None


# --- updating ---------------------------------------------------------------


def test_a_day_in_two_databases_has_one_total_and_one_median(write, on_chain):
    """The medians of the parts are 1,000 and 9,000. The day's is neither, nor their mean."""
    write(ZERO, [(1, DAY_ONE, 1, [(100, 400), (100, 400), (300, 400)])])
    write(ONE, [(2, DAY_ONE, 1, [(900, 400), (900, 400)])])
    on_chain((1, ZERO), (2, ONE))

    update()

    assert days() == {FIRST: (2_300, 3_000.0)}


def test_a_database_that_has_not_changed_is_left_alone(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [(100, 400)])])
    on_chain((1, ZERO))
    assert update().processed == [ZERO]

    again = update()

    assert (again.processed, again.skipped, again.unchanged) == ([], [ZERO], 1)


def test_processing_again_replaces_rather_than_adds(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [(100, 400)]), (2, DAY_ONE, 1, [(300, 400)])])
    on_chain((1, ZERO))
    update()
    on_chain((1, ZERO), (2, ZERO))

    update()

    assert days() == {FIRST: (400, 2_000.0)}
    assert read("SELECT count(*) FROM db_rates") == [(2,)]


def test_a_block_that_left_the_main_chain_takes_its_fees_and_its_day_away(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [(100, 400)]), (2, DAY_TWO, 1, [(300, 400)])])
    on_chain((1, ZERO), (2, ZERO))
    update()
    on_chain((1, ZERO))

    update()

    assert days() == {FIRST: (100, 1_000.0)}
    assert read("SELECT count(*) FROM db_rates") == [(1,)]


def test_a_block_whose_coins_are_not_known_is_waited_for(write, on_chain):
    """Its day must not read as one that paid nothing."""
    late = [(200, 400)]
    write(ZERO, [(1, DAY_ONE, 1, [(100, 400)]), (2, DAY_TWO, 0, late)])
    on_chain((1, ZERO), (2, ZERO))

    update()
    assert days() == {FIRST: (100, 1_000.0)}
    assert update().processed == [ZERO], "still not finished"

    write(ZERO, [(1, DAY_ONE, 1, [(100, 400)]), (2, DAY_TWO, 1, late)])
    update()
    assert days() == {FIRST: (100, 1_000.0), SECOND: (200, 2_000.0)}
    assert update().processed == []


def test_the_genesis_block_is_not_waited_for(write, chain):
    write(ZERO, [(1, DAY_ONE, 0, [])])
    chain([(1, ZERO)])

    update()

    assert days() == {FIRST: (0, None)}
    assert update().processed == []


def test_a_failure_leaves_what_was_there(write, on_chain, monkeypatch):
    write(ZERO, [(1, DAY_ONE, 1, [(100, 400)]), (2, DAY_ONE, 1, [(300, 400)])])
    on_chain((1, ZERO))
    update()
    on_chain((1, ZERO), (2, ZERO))

    def fail(*_):
        raise RuntimeError("stopped")

    with monkeypatch.context() as patched:
        patched.setattr(fees_database, "_total", fail)
        with pytest.raises(RuntimeError, match="stopped"):
            update()

    assert days() == {FIRST: (100, 1_000.0)}
    assert update().processed == [ZERO], "and it is still to be done"


def test_the_database_is_left_read_only(write, on_chain):
    write(ZERO, [(1, DAY_ONE, 1, [])])
    on_chain((1, ZERO))

    update()

    assert stat.S_IMODE(paths.fees_db().stat().st_mode) == databases.READ_ONLY_MODE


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

    fees_database.update(verbose=True)
    assert f"{fees_database.AGGREGATION} 1/1" in capsys.readouterr().out

    update()
    assert capsys.readouterr().out == ""
