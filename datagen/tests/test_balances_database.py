"""Tests for the database of how many addresses hold how much.

Each test builds its own block databases and chain, so no real drive is read.
"""
from __future__ import annotations

import datetime
import os
import random
import sqlite3
from collections import defaultdict
from types import SimpleNamespace

import numpy
import pytest

from datagen import balances_database, paths
from datagen.block_database import MAX_SCRIPT_BYTES, SCHEMA
from datagen.daily_tx_size import BUCKETS

DAY = 86_400
START = 1_599_955_200  # midnight UTC, 2020-09-13
BITCOIN = 100_000_000

ALICE, BOB, CAROL = b"\x51", b"\x52", b"\x53"


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


def date(day: int) -> str:
    return (datetime.date(2020, 9, 13) + datetime.timedelta(days=day)).isoformat()


@pytest.fixture
def build(temporary_database_dir):
    """Write a chain from ``(day, changes)`` blocks, ``per_file`` of them in a database.

    The changes are ``(script, satoshi)``: received above zero, spent below. A
    genesis block goes before them. ``day`` can be a fraction.
    """
    def _build(blocks, *, per_file=2, undo=lambda height: True, branch=0):
        for path in temporary_database_dir.glob("blk*.db"):
            path.unlink()
        paths.chain_db().unlink(missing_ok=True)
        chain = sqlite3.connect(paths.chain_db())
        chain.execute("CREATE TABLE block (hash BLOB, time INTEGER, undo INTEGER)")
        chain.execute("CREATE TABLE main_chain (height INTEGER, hash BLOB, db_file TEXT)")
        genesis = (0, [(b"\x50", 50 * BITCOIN)])
        opened = {}
        for height, (day, changes) in enumerate([genesis, *blocks]):
            name = f"blk{height // per_file:05}.db"
            if name not in opened:
                opened[name] = sqlite3.connect(temporary_database_dir / name)
                for table in SCHEMA:
                    opened[name].execute(table)
            database = opened[name]
            time, known = int(START + day * DAY), int(height > 0 and undo(height))
            block = raw(height + 1000 * branch)
            chain.execute("INSERT INTO block VALUES (?, ?, ?)", (block, time, known))
            chain.execute("INSERT INTO main_chain VALUES (?, ?, ?)", (height, block, name))
            database.execute(
                "INSERT INTO block VALUES (?, ?, ?, ?, 1, 1, X'', ?)",
                (height, block, raw(0), time, known),
            )
            database.execute("INSERT INTO tx VALUES (?, ?, ?, 1, 4)", (height, height, block))
            for position, (script, satoshi) in enumerate(changes):
                if satoshi >= 0:
                    database.execute("INSERT INTO out VALUES (?, ?, ?, ?)",
                                     (height, position, satoshi, script))
                elif known:
                    database.execute("INSERT INTO spent VALUES (?, ?, ?, 0, ?, ?, 1, 0)",
                                     (height, position, raw(0), -satoshi, script))
        for connection in (chain, *opened.values()):
            connection.commit()
            connection.close()
        for name in opened:
            os.chmod(temporary_database_dir / name, 0o444)

    return _build


def update(**options):
    return balances_database.update(verbose=False, **options)


def query(sql):
    connection = sqlite3.connect(f"file:{paths.balances_db()}?mode=ro", uri=True)
    try:
        return connection.execute(sql).fetchall()
    finally:
        connection.close()


def days():
    """``{date: {band: (addresses, satoshi)}}``, without the empty bands."""
    found = defaultdict(dict)
    for day, bucket, addresses, satoshi in query("SELECT * FROM days"):
        found[day]
        if addresses or satoshi:
            found[day][bucket] = (addresses, satoshi)
    return dict(found)


def band(satoshi: int) -> str:
    return next(b.label for b in BUCKETS if b.lower <= satoshi and (not b.upper or satoshi < b.upper))


def counted_by_hand(blocks):
    """The same, one block and one address at a time."""
    held, found = defaultdict(int), {date(0): {}}
    for day, changes in blocks:
        for script, satoshi in changes:
            held[script] += satoshi
        bands = defaultdict(lambda: (0, 0))
        for satoshi in held.values():
            if satoshi:
                addresses, worth = bands[band(satoshi)]
                bands[band(satoshi)] = (addresses + 1, worth + satoshi)
        found[date(int(day))] = dict(bands)
    return found


def random_blocks(seed, count=60, people=40):
    """Payments among a few people, who never spend more than they hold."""
    chance = random.Random(seed)
    scripts = [bytes([0x51, person]) for person in range(people)]
    held, blocks, day = defaultdict(int), [], 0
    for _ in range(count):
        day += chance.choice([0, 0, 0, 1, 1, 3])
        changes = [(chance.choice(scripts), chance.choice([1, 546, 10**6, 50 * BITCOIN, 10**12]))]
        for script in chance.sample(scripts, 6):
            if held[script]:
                part = chance.choice([held[script], chance.randint(1, held[script])])
                changes += [(script, -part), (chance.choice(scripts), part)]
        for script, satoshi in changes:
            held[script] += satoshi
        blocks.append((day, changes))
    return blocks


# --- what is counted --------------------------------------------------------


def test_an_address_is_in_the_band_of_what_it_holds_at_the_end_of_the_day(build):
    build([
        (0, [(ALICE, 5 * BITCOIN)]),
        (1, [(ALICE, -5 * BITCOIN), (BOB, 3 * BITCOIN), (ALICE, 2 * BITCOIN)]),
        (2, [(BOB, -3 * BITCOIN), (CAROL, 3 * BITCOIN - 1_000)]),
    ])
    update()

    assert days() == {
        "2020-09-13": {"1-10 BTC": (1, 5 * BITCOIN)},
        "2020-09-14": {"1-10 BTC": (2, 5 * BITCOIN)},
        # Bob holds nothing, so he is nowhere.
        "2020-09-15": {"1-10 BTC": (2, 5 * BITCOIN - 1_000)},
    }


@pytest.mark.parametrize("bucket", BUCKETS, ids=lambda bucket: bucket.label)
def test_a_band_holds_its_lower_bound_and_not_its_upper(build, bucket):
    amounts = [max(bucket.lower, 1), (bucket.upper or 10**13) - 1]
    build([(0, [(ALICE, amounts[0]), (BOB, amounts[1])])])
    update()

    assert days() == {"2020-09-13": {bucket.label: (2, sum(amounts))}}


def test_a_day_is_what_it_was_at_its_end_and_not_in_between(build):
    build([(0, [(ALICE, BITCOIN)]), (0.5, [(ALICE, -BITCOIN), (BOB, BITCOIN)]),
           (0.9, [(BOB, -BITCOIN), (ALICE, BITCOIN)])])
    update()

    assert days() == {"2020-09-13": {"1-10 BTC": (1, BITCOIN)}}


@pytest.mark.parametrize("script", [None, b"\x51" * (MAX_SCRIPT_BYTES + 1)], ids=["data", "too long"])
def test_what_nobody_can_spend_is_held_by_nobody(build, script):
    build([(0, [(script, BITCOIN), (ALICE, BITCOIN)])])
    update()

    # Nor does the genesis block count.
    assert days() == {"2020-09-13": {"1-10 BTC": (1, BITCOIN)}}


def test_an_address_paid_nothing_does_not_count(build):
    build([(0, [(ALICE, 0), (BOB, 1)])])
    update()

    assert days() == {"2020-09-13": {"0-0.001 BTC": (1, 1)}}


def test_every_band_of_a_day_is_there_and_a_day_without_blocks_is_not(build):
    build([(0, [(ALICE, 1)]), (3, [(BOB, 1)])])
    update()

    assert query("SELECT date, count(*) FROM days GROUP BY date") == [
        ("2020-09-13", len(BUCKETS)), ("2020-09-16", len(BUCKETS)),
    ]


def test_a_block_that_states_an_earlier_day_counts_on_the_day_before_it_on_the_chain(build):
    # The coin is spent in a block that says it is from the day before.
    build([(0, [(CAROL, 7)]), (1.01, [(ALICE, BITCOIN)]), (0.99, [(ALICE, -BITCOIN), (BOB, BITCOIN)])])
    update()

    assert days() == {
        "2020-09-13": {"0-0.001 BTC": (1, 7)},
        "2020-09-14": {"0-0.001 BTC": (1, 7), "1-10 BTC": (1, BITCOIN)},
    }


def test_an_address_that_would_hold_less_than_nothing_stops_the_run(build):
    build([(0, [(ALICE, 5)]), (1, [(ALICE, -6)])])

    with pytest.raises(RuntimeError, match="held -1 satoshi on 2020-09-14"):
        update()
    assert query("SELECT count(*) FROM days") == [(0,)]


# --- the same answer, however it is reached ---------------------------------


@pytest.mark.parametrize("seed", range(5))
def test_random_payments_are_what_counting_by_hand_gives(build, seed):
    blocks = random_blocks(seed)
    build(blocks, per_file=7)
    update()

    assert days() == counted_by_hand(blocks)


def test_blocks_are_followed_by_height_and_not_by_the_file_they_are_in(build):
    """A node stores blocks as they arrive, so a coin can be spent in an earlier file."""
    blocks = random_blocks(1)
    build(blocks, per_file=7)
    names = sorted(path.name for path in paths.database_dir().glob("blk*.db"))
    chain = sqlite3.connect(paths.chain_db())
    for name, other in zip(names, reversed(names)):
        (paths.database_dir() / name).rename(paths.database_dir() / f"new-{other}")
        chain.execute("UPDATE main_chain SET db_file = 'new-' || ? WHERE db_file = ?", (other, name))
    chain.commit()
    chain.close()
    update()

    assert days() == counted_by_hand(blocks)


def test_several_at_once_give_the_same_answer(build):
    blocks = random_blocks(2)
    build(blocks, per_file=7)

    assert len(update(at_once=3).processed) == 9
    assert days() == counted_by_hand(blocks)


def test_going_on_gives_the_same_answer_as_starting_again(build):
    blocks = random_blocks(3)
    for upto in (1, 5, 6, 30, 31, 58, 60):
        build(blocks[:upto], per_file=7)
        update()
        assert days() == counted_by_hand(blocks[:upto]), upto


# --- going on ---------------------------------------------------------------


def test_nothing_is_read_when_there_is_no_new_block(build, monkeypatch):
    build(random_blocks(4), per_file=7)
    update()
    monkeypatch.setattr(balances_database, "_reduce", lambda *_: pytest.fail("nothing to do"))

    assert update() == ([], 0)


def test_only_the_databases_with_newer_blocks_than_the_kept_ones_are_read(build):
    blocks = [(day, [(ALICE, 1)]) for day in range(10)]
    build(blocks[:9])
    update()
    build(blocks)

    # Blocks 1 to 7 are kept: they are of the days up to the 19th.
    assert update() == (["blk00004.db", "blk00005.db"], 3)


def test_the_newest_blocks_can_still_be_replaced(build):
    blocks = [(day, [(ALICE, BITCOIN)]) for day in range(6)]
    build(blocks)
    update()
    replaced = [*blocks[:4], (4, [(BOB, 3)])]
    build(replaced)
    chain = sqlite3.connect(paths.chain_db())
    os.chmod(paths.database_dir() / "blk00002.db", 0o644)
    database = sqlite3.connect(paths.database_dir() / "blk00002.db")
    for connection, table in ((chain, "block"), (chain, "main_chain"), (database, "block")):
        connection.execute(f"UPDATE {table} SET hash = ? WHERE hash = ?", (raw(77), raw(5)))
        connection.commit()
    chain.close()
    database.close()
    update()

    assert days() == counted_by_hand(replaced)


def test_a_chain_that_changed_below_the_kept_balances_stops_the_run(build):
    blocks = random_blocks(5)
    build(blocks)
    update()
    before = days()
    build(blocks, branch=1)

    with pytest.raises(RuntimeError, match="not on the main chain any more"):
        update()
    assert days() == before


def test_a_block_whose_spent_coins_are_not_known_is_waited_for(build):
    blocks = [(day, [(ALICE, BITCOIN)]) for day in range(5)]
    build(blocks, undo=lambda height: height != 4)
    update()
    assert days() == counted_by_hand(blocks[:3])

    build(blocks)
    update()
    assert days() == counted_by_hand(blocks)


def test_a_database_without_a_block_it_should_hold_stops_the_run(build):
    build([(0, [(ALICE, 1)]), (1, [(ALICE, 1)])])
    path = paths.database_dir() / "blk00001.db"
    os.chmod(path, 0o644)
    connection = sqlite3.connect(path)
    connection.execute("DELETE FROM block")
    connection.commit()
    connection.close()

    with pytest.raises(RuntimeError, match="holds 0 of the 1 blocks"):
        update()


# --- stopping ---------------------------------------------------------------


def test_a_run_that_stops_does_not_read_a_database_twice(build, monkeypatch):
    blocks = random_blocks(6)
    build(blocks, per_file=20)
    real = balances_database._reduce

    def stopping(source, days):
        if source.database.name == "blk00002.db":
            raise KeyboardInterrupt
        return real(source, days)

    with monkeypatch.context() as patched:
        patched.setattr(balances_database, "_reduce", stopping)
        with pytest.raises(KeyboardInterrupt):
            update()

    assert update().processed == ["blk00002.db", "blk00003.db"]
    assert days() == counted_by_hand(blocks)


@pytest.mark.parametrize("stop_at", ["_follow_part", "_store"])
def test_a_run_that_stops_later_loses_nothing(build, monkeypatch, stop_at):
    blocks = random_blocks(7)
    build(blocks[:40], per_file=20)
    update()

    def stop(*_):
        raise KeyboardInterrupt

    build(blocks, per_file=20)
    with monkeypatch.context() as patched:
        patched.setattr(balances_database, stop_at, stop)
        with pytest.raises(KeyboardInterrupt):
            update()
    assert days() == counted_by_hand(blocks[:40])

    assert update().processed == []
    assert days() == counted_by_hand(blocks)


def test_a_chain_that_changed_during_the_run_stops_it(build, monkeypatch):
    build(random_blocks(8))
    real = balances_database._follow

    def changing(*arguments):
        os.utime(paths.chain_db(), ns=(1, 1))
        return real(*arguments)

    monkeypatch.setattr(balances_database, "_follow", changing)
    with pytest.raises(RuntimeError, match="changed during the run"):
        update()
    assert query("SELECT count(*) FROM days") == [(0,)]


def test_a_full_drive_stops_the_run(build, monkeypatch):
    build([(0, [(ALICE, 1)])])
    monkeypatch.setattr(balances_database.shutil, "disk_usage", lambda _: SimpleNamespace(free=10**9))

    with pytest.raises(RuntimeError, match="only 1.0 GB left"):
        update()


# --- what is left behind ----------------------------------------------------


def test_only_the_kept_balances_are_left(build):
    blocks = [(day, [(ALICE, 1), (raw(day), 5), (BOB, 2 if day < 3 else -1)]) for day in range(6)]
    build(blocks)
    update()

    # Day 3 is the last that is two days older than the newest.
    assert [path.name for path in paths.balances_dir().iterdir()] == ["height-4"]
    parts = sorted((paths.balances_dir() / "height-4").iterdir())
    assert len(parts) == balances_database.PARTS
    kept = numpy.concatenate(
        [numpy.fromfile(part, balances_database.BALANCE) for part in parts])
    assert sorted(kept["satoshi"]) == [4, 5, 5, 5, 5, 5]
    assert (numpy.diff(kept["script"].astype(object)) > 0).all()


def test_an_address_that_holds_nothing_is_not_kept(build):
    build([(0, [(ALICE, 5)]), (1, [(ALICE, -5), (BOB, 5)]), (9, [(CAROL, 1)])])
    update()

    kept = [part.stat().st_size for part in (paths.balances_dir() / "height-2").iterdir()]
    assert sum(kept) == balances_database.BALANCE.itemsize


# --- the command ------------------------------------------------------------


def test_the_command_says_what_it_did(build, capsys):
    build([(0, [(ALICE, 1)])])

    assert balances_database.main(["--at-once", "2"]) == 0
    assert "up to date: 1 databases read, 1 days written" in capsys.readouterr().out


def test_the_command_reports_a_failure(temporary_database_dir, capsys):
    assert balances_database.main(["-q"]) == 1
    assert "FileNotFoundError" in capsys.readouterr().err


def test_no_fewer_than_one_at_once(temporary_database_dir):
    with pytest.raises(ValueError):
        update(at_once=0)
    with pytest.raises(SystemExit):
        balances_database.main(["--at-once", "0"])
