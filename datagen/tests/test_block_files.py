"""Tests for turning block files into databases.

No real block file, no real crawler and no real drive: the crawler is a script
the test writes, and a "block file" simply holds the SQL it should print.
"""
from __future__ import annotations

import sqlite3
import stat
from pathlib import Path

import pytest

from datagen import block_database, block_files, paths, sync_progress, thermal_guard


@pytest.fixture(autouse=True)
def temporary_drives(monkeypatch, tmp_path):
    blocks = tmp_path / "blocks"
    database = tmp_path / "db"
    blocks.mkdir()
    database.mkdir()
    monkeypatch.setenv(paths.BLOCKS_DIR_VARIABLE, str(blocks))
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(database))
    monkeypatch.setattr(thermal_guard, "wait_until_cool", lambda **_: None)
    # The "drive" here is tmp_path, which is not a database drive and holds
    # whatever room the machine happens to have. Left in place, the real
    # floor makes every test in this file depend on the free space of
    # whichever filesystem TMPDIR points at -- and on 2026-12-27 it did:
    # cron has no TMPDIR, /tmp sat on a 34 GB root with 13 GB free, and
    # eight tests about parsing and resuming failed reporting a disk none of
    # them writes to. The sync read that as "the datasets are bad" and
    # published nothing for an hour. The test that is about the floor sets
    # its own value and is unaffected.
    monkeypatch.setattr(block_files, "MIN_FREE_BYTES", 0)
    return blocks, database


@pytest.fixture
def crawler(temporary_drives):
    """Install a crawler that prints whatever the block file holds."""
    _, database = temporary_drives

    def _install(script: str = '#!/bin/sh\ncat "$1"\n') -> None:
        binary = paths.crawl_binary()
        binary.write_text(script, encoding="utf-8")
        binary.chmod(0o755)

    _install()
    return _install


@pytest.fixture
def block_file(temporary_drives):
    """Write a block file holding what the crawler prints for ``(block, parent, time)`` rows.

    Blocks named in ``undo`` have their undo data.
    """
    blocks, _ = temporary_drives

    def _write(name: str = "blk00000.dat", *, blocks_in_file=((1, 0, 100),), undo=()) -> Path:
        lines = []
        for block, parent, time in blocks_in_file:
            lines += [
                f"insert into block (hash, prev_hash, time, bits, size, coinbase) values "
                f"(X'{block:064X}', X'{parent:064X}', {time}, 1, 285, X'04');",
                f"insert into tx (block_hash, hash, size, weight) values "
                f"(X'{block:064X}', X'{block:063X}A', 204, 816);",
                f"insert into out (tx_hash, count, amount, pub_key) values "
                f"(X'{block:063X}A', 0, 5000000000, X'AB');",
            ]
            if block in undo:
                lines.append(f"update block set undo = 1 where hash = X'{block:064X}';")
        path = blocks / name
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    return _write


def _rows(database, query):
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


# --- finding the work -------------------------------------------------------


def test_block_files_are_listed_in_order(block_file):
    block_file("blk00002.dat")
    block_file("blk00000.dat")
    block_file("blk00001.dat")

    assert [p.name for p in block_files.all_block_files()] == [
        "blk00000.dat", "blk00001.dat", "blk00002.dat",
    ]


def test_other_files_in_the_blocks_directory_are_ignored(temporary_drives, block_file):
    blocks, _ = temporary_drives
    block_file("blk00000.dat")
    (blocks / "rev00000.dat").write_text("not a block file", encoding="utf-8")
    (blocks / "index").mkdir()

    assert [p.name for p in block_files.all_block_files()] == ["blk00000.dat"]


def test_the_recorded_file_is_parsed_again_not_skipped(block_file):
    """The newest block file is the one the node is still appending to."""
    block_file("blk00000.dat")
    recorded = block_file("blk00001.dat")
    block_file("blk00002.dat")
    sync_progress.save({sync_progress.LAST_DAT_FILE: str(recorded)})

    assert [p.name for p in block_files.pending_files()] == ["blk00001.dat", "blk00002.dat"]


def test_with_no_block_files_there_is_nothing_pending():
    assert block_files.pending_files() == []


def test_a_recorded_file_that_is_gone_is_refused(block_file, temporary_drives):
    """Carrying on would silently re-parse the whole chain."""
    blocks, _ = temporary_drives
    block_file("blk00000.dat")
    sync_progress.save({sync_progress.LAST_DAT_FILE: str(blocks / "blk09999.dat")})

    with pytest.raises(ValueError, match="would start over from the first block"):
        block_files.pending_files()


def test_the_database_is_named_after_the_block_file(block_file):
    path = block_file("blk00042.dat")

    assert block_files.database_for(path).name == "blk00042.db"
    assert block_files.database_for(path).parent == paths.database_dir()


# --- one file, end to end ---------------------------------------------------


def test_a_parsed_database_is_left_read_only(crawler, block_file):
    path = block_file()

    database = block_files.parse_one(path)

    assert stat.S_IMODE(database.stat().st_mode) == block_database.READ_ONLY_MODE


def test_the_database_is_left_read_only_even_when_loading_fails(crawler, block_file):
    path = block_file()
    database = block_files.parse_one(path)
    crawler('#!/bin/sh\nexit 1\n')

    with pytest.raises(RuntimeError):
        block_files.parse_one(path)

    assert stat.S_IMODE(database.stat().st_mode) == block_database.READ_ONLY_MODE


# --- the chain --------------------------------------------------------------


def test_blocks_reach_the_chain_tagged_with_their_database(crawler, block_file):
    path = block_file("blk00007.dat", blocks_in_file=((1, 0, 100), (2, 1, 200)))

    block_files.parse_one(path)

    rows = _rows(paths.chain_db(), "SELECT count(*), min(db_file), max(db_file) FROM block")
    assert rows == [(2, "blk00007.db", "blk00007.db")]


def test_a_block_in_two_files_keeps_the_first_one_that_held_it(crawler, block_file):
    first = block_file("blk00000.dat", blocks_in_file=((1, 0, 100),))
    second = block_file("blk00001.dat", blocks_in_file=((1, 0, 100), (2, 1, 200)))

    block_files.parse_one(first)
    block_files.parse_one(second)

    rows = dict(_rows(paths.chain_db(), "SELECT hex(hash), db_file FROM block"))
    assert rows[f"{1:064X}"] == "blk00000.db", "the earlier file stays canonical"
    assert rows[f"{2:064X}"] == "blk00001.db"


# --- the whole run ----------------------------------------------------------


def test_every_pending_file_is_parsed_and_recorded(crawler, block_file):
    block_file("blk00000.dat", blocks_in_file=((1, 0, 100),))
    block_file("blk00001.dat", blocks_in_file=((2, 1, 200),))

    written = block_files.parse_pending(verbose=False)

    assert [p.name for p in written] == ["blk00000.db", "blk00001.db"]
    assert sync_progress.load()[sync_progress.LAST_DAT_FILE].endswith("blk00001.dat")
    assert _rows(paths.chain_db(), "SELECT count(*) FROM block")[0][0] == 2


def test_a_failure_leaves_the_pointer_on_the_file_before_it(crawler, block_file, temporary_drives):
    """So the next run repeats only what did not finish."""
    blocks, _ = temporary_drives
    block_file("blk00000.dat", blocks_in_file=((1, 0, 100),))
    (blocks / "blk00001.dat").write_text("this is not sql at all;\n", encoding="utf-8")

    with pytest.raises(RuntimeError):
        block_files.parse_pending(verbose=False)

    assert sync_progress.load()[sync_progress.LAST_DAT_FILE].endswith("blk00000.dat")


def test_the_drive_is_given_time_to_cool_between_files(monkeypatch, crawler, block_file):
    block_file("blk00000.dat")
    block_file("blk00001.dat")
    waits = []
    monkeypatch.setattr(thermal_guard, "wait_until_cool", lambda **kwargs: waits.append(kwargs))

    block_files.parse_pending(verbose=False)

    assert len(waits) == 2, "once before each file"


def test_nothing_runs_when_the_blocks_drive_is_not_mounted(monkeypatch, tmp_path, crawler):
    monkeypatch.setenv(paths.BLOCKS_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_BLOCKS_DIR"):
        block_files.parse_pending(verbose=False)


# --- undo data that arrives late --------------------------------------------


def test_an_earlier_file_is_parsed_again_until_its_undo_data_comes(crawler, block_file):
    first = ((1, 0, 100), (2, 1, 200))
    block_file("blk00000.dat", blocks_in_file=first)
    block_file("blk00001.dat", blocks_in_file=((3, 2, 300),), undo=(3,))
    block_files.parse_pending(verbose=False)

    again = block_files.parse_pending(verbose=False)
    assert [path.name for path in again] == ["blk00000.db", "blk00001.db"]
    assert sync_progress.load()[sync_progress.LAST_DAT_FILE].endswith("blk00001.dat")

    block_file("blk00000.dat", blocks_in_file=first, undo=(2,))
    block_files.parse_pending(verbose=False)
    after = block_files.parse_pending(verbose=False)
    assert [path.name for path in after] == ["blk00001.db"]


def test_the_newest_file_is_parsed_once_even_while_it_waits(crawler, block_file):
    block_file("blk00000.dat", blocks_in_file=((1, 0, 100), (2, 1, 200)))
    block_files.parse_pending(verbose=False)

    assert len(block_files.parse_pending(verbose=False)) == 1


def test_a_failure_on_an_earlier_file_does_not_move_the_pointer_back(crawler, block_file):
    block_file("blk00000.dat", blocks_in_file=((1, 0, 100), (2, 1, 200)))
    block_file("blk00001.dat", blocks_in_file=((3, 2, 300),), undo=(3,))
    block_files.parse_pending(verbose=False)
    crawler('#!/bin/sh\nexit 1\n')

    with pytest.raises(RuntimeError, match="blk00000"):
        block_files.parse_pending(verbose=False)

    assert sync_progress.load()[sync_progress.LAST_DAT_FILE].endswith("blk00001.dat")


def test_undo_records_that_fit_no_block_are_mentioned(crawler, block_file, capsys):
    path = block_file()
    crawler('#!/bin/sh\ncat "$1"\necho "Rev record at byte 8 matches no block." >&2\n')

    block_files.parse_one(path)

    assert "undo records that fit no block: 1. The first: Rev record at byte 8" in capsys.readouterr().out


def test_databases_of_another_layout_are_refused_and_left_alone(crawler, block_file):
    block_file()
    connection = sqlite3.connect(paths.chain_db())
    connection.execute("CREATE TABLE block (hash BLOB, prev_hash BLOB, time INTEGER, db_file TEXT)")
    connection.close()
    before = paths.chain_db().read_bytes()

    with pytest.raises(RuntimeError, match="another layout"):
        block_files.parse_pending(verbose=False)

    assert paths.chain_db().read_bytes() == before
    assert not (paths.database_dir() / "blk00000.db").exists()


# --- several files at once ---------------------------------------------------


def _five_files(block_file):
    """Five files, one new block in each; block 1 is in the second one as well."""
    block_file("blk00000.dat", blocks_in_file=((1, 0, 100),))
    block_file("blk00001.dat", blocks_in_file=((1, 0, 100), (2, 1, 200)), undo=(2,))
    for number in (2, 3, 4):
        block_file(f"blk{number:05d}.dat", blocks_in_file=((number + 1, number, 300),),
                   undo=(number + 1,))


# The first file takes longest, so the ones after it are done before it is.
SLOW_FIRST = '#!/bin/sh\ncase "$1" in *blk00000*) sleep 0.5;; esac\ncat "$1"\n'


def test_files_loaded_at_once_are_recorded_in_order(crawler, block_file):
    _five_files(block_file)
    crawler(SLOW_FIRST)

    written = block_files.parse_pending(at_once=3, verbose=False)

    assert [path.name for path in written] == [f"blk{n:05d}.db" for n in range(5)]
    assert _rows(paths.chain_db(), "SELECT count(*) FROM block") == [(5,)]
    assert _rows(paths.chain_db(), "SELECT db_file FROM block WHERE prev_hash = zeroblob(32)") == [
        ("blk00000.db",)
    ], "a block in two files belongs to the first, whichever was done first"
    assert sync_progress.load()[sync_progress.LAST_DAT_FILE].endswith("blk00004.dat")


def test_no_more_files_are_started_than_asked(crawler, block_file, tmp_path):
    _five_files(block_file)
    log = tmp_path / "log"
    crawler(f'#!/bin/sh\necho start >> {log}\nsleep 0.1\ncat "$1"\necho end >> {log}\n')

    block_files.parse_pending(at_once=2, verbose=False)

    running, most = 0, 0
    for line in log.read_text().splitlines():
        running += 1 if line == "start" else -1
        most = max(most, running)
    assert most == 2


def test_a_failure_among_several_keeps_what_came_before_and_can_be_resumed(crawler, block_file):
    _five_files(block_file)
    crawler('#!/bin/sh\ncase "$1" in *blk00002*) exit 1;; esac\ncat "$1"\n')

    with pytest.raises(RuntimeError, match="blk00002"):
        block_files.parse_pending(at_once=3, verbose=False)
    assert sync_progress.load()[sync_progress.LAST_DAT_FILE].endswith("blk00001.dat")

    crawler()
    block_files.parse_pending(at_once=3, verbose=False)
    assert _rows(paths.chain_db(), "SELECT count(*) FROM block") == [(5,)]
    assert sync_progress.load()[sync_progress.LAST_DAT_FILE].endswith("blk00004.dat")


def test_these_tests_do_not_depend_on_the_machine_s_free_space(temporary_drives):
    """Pinned, because removing it fails nothing where there is room.

    A test file that consults the real drive passes on a roomy machine and
    fails on a full one, and the only thing that notices is whatever reads
    the suite's verdict -- here the hourly sync, which refuses to publish
    and does not say why.
    """
    assert block_files.MIN_FREE_BYTES == 0


@pytest.mark.parametrize("at_once", [1, 2])
def test_nothing_is_started_when_the_drive_is_nearly_full(monkeypatch, crawler, block_file, at_once):
    block_file()
    monkeypatch.setattr(block_files, "MIN_FREE_BYTES", 10**18)

    with pytest.raises(RuntimeError, match="Make room and run this again"):
        block_files.parse_pending(at_once=at_once, verbose=False)

    assert not (paths.database_dir() / "blk00000.db").exists()


def test_less_than_one_file_at_a_time_is_refused():
    with pytest.raises(ValueError, match="at_once"):
        block_files.parse_pending(at_once=0)
