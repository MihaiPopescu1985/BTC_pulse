"""Tests for turning block files into databases.

No real block file, no real crawler and no real drive: the crawler is a script
the test writes, and a "block file" simply holds the SQL it should print.
"""
from __future__ import annotations

import os
import sqlite3
import stat

import pytest

from datagen import block_files, paths, sync_progress, thermal_guard


@pytest.fixture(autouse=True)
def temporary_drives(monkeypatch, tmp_path):
    blocks = tmp_path / "blocks"
    database = tmp_path / "db"
    blocks.mkdir()
    database.mkdir()
    monkeypatch.setenv(paths.BLOCKS_DIR_VARIABLE, str(blocks))
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(database))
    monkeypatch.setattr(thermal_guard, "wait_until_cool", lambda **_: None)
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
    """Write a block file whose contents are the SQL the crawler will print."""
    blocks, _ = temporary_drives

    def _write(name: str = "blk00000.dat", *, blocks_in_file=((1, 0, 100),)) -> "os.PathLike":
        statements = []
        for block_id, previous_id, timestamp in blocks_in_file:
            block_hash = f"{block_id:064X}"
            previous_hash = f"{previous_id:064X}"
            tx_hash = f"{block_id:063X}A"
            statements += [
                f"insert into block (hash, prev_hash, time) values "
                f"(X'{block_hash}', X'{previous_hash}', {timestamp});",
                f"insert into tx (block_hash, hash) values (X'{block_hash}', X'{tx_hash}');",
                f"insert into out (tx_hash, count, amount, pub_key) values "
                f"(X'{tx_hash}', 0, 5000000000, X'AB');",
            ]
        path = blocks / name
        path.write_text("\n".join(statements) + "\n", encoding="utf-8")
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


# --- the schema -------------------------------------------------------------


def test_a_new_database_has_the_three_tables(temporary_drives):
    _, database_dir = temporary_drives
    database = database_dir / "blk00000.db"

    block_files.create_database(database)

    tables = {name for (name,) in _rows(database, "SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {"block", "tx", "out"}


# --- loading ----------------------------------------------------------------


def test_what_the_crawler_prints_ends_up_in_the_database(crawler, block_file):
    path = block_file(blocks_in_file=((1, 0, 100), (2, 1, 200)))
    database = block_files.database_for(path)
    block_files.create_database(database)

    block_files.load_crawler_output(database, path)

    assert _rows(database, "SELECT count(*) FROM block")[0][0] == 2
    assert _rows(database, "SELECT count(*) FROM tx")[0][0] == 2
    assert _rows(database, "SELECT sum(amount) FROM out")[0][0] == 10_000_000_000


def test_loading_the_same_file_twice_changes_nothing(crawler, block_file):
    path = block_file(blocks_in_file=((1, 0, 100),))
    database = block_files.database_for(path)
    block_files.create_database(database)

    block_files.load_crawler_output(database, path)
    block_files.load_crawler_output(database, path)

    assert _rows(database, "SELECT count(*) FROM block")[0][0] == 1


def test_foreign_keys_are_really_enforced(crawler, block_file, temporary_drives):
    """Declaring the pragma inside the transaction, as before, enforced nothing."""
    blocks, _ = temporary_drives
    path = blocks / "blk00000.dat"
    path.write_text(
        "insert into out (tx_hash, count, amount, pub_key) values "
        "(X'00000000000000000000000000000000000000000000000000000000000000AA', 0, 1, X'AB');\n",
        encoding="utf-8",
    )
    database = block_files.database_for(path)
    block_files.create_database(database)

    with pytest.raises(RuntimeError, match="FOREIGN KEY|foreign key"):
        block_files.load_crawler_output(database, path)

    assert _rows(database, "SELECT count(*) FROM out")[0][0] == 0


def test_a_crawler_that_fails_commits_nothing(crawler, block_file):
    path = block_file(blocks_in_file=((1, 0, 100),))
    database = block_files.database_for(path)
    block_files.create_database(database)
    crawler('#!/bin/sh\ncat "$1"\necho "crawl: unexpected end of file" >&2\nexit 3\n')

    with pytest.raises(RuntimeError, match="the crawler failed on .*exit 3.*unexpected end of file"):
        block_files.load_crawler_output(database, path)

    assert _rows(database, "SELECT count(*) FROM block")[0][0] == 0, (
        "partial output must never be committed"
    )


def test_sql_the_loader_rejects_commits_nothing(crawler, block_file, temporary_drives):
    blocks, _ = temporary_drives
    path = blocks / "blk00000.dat"
    path.write_text(
        "insert into block (hash, prev_hash, time) values (X'01', X'00', 1);\n"
        "this is not sql at all;\n",
        encoding="utf-8",
    )
    database = block_files.database_for(path)
    block_files.create_database(database)

    with pytest.raises(RuntimeError, match="blk00000"):
        block_files.load_crawler_output(database, path)

    assert _rows(database, "SELECT count(*) FROM block")[0][0] == 0


def test_a_missing_crawler_says_where_it_was_looked_for(block_file):
    path = block_file()
    database = block_files.database_for(path)
    block_files.create_database(database)

    with pytest.raises(FileNotFoundError, match="the crawler is not at"):
        block_files.load_crawler_output(database, path)


def test_a_missing_loader_is_reported_before_any_work(monkeypatch, crawler, block_file):
    block_file()
    monkeypatch.setattr(block_files.shutil, "which", lambda command: None)

    with pytest.raises(FileNotFoundError, match="is needed to load the crawler's output"):
        block_files.parse_pending(verbose=False)


# --- one file, end to end ---------------------------------------------------


def test_a_parsed_database_is_left_read_only(crawler, block_file):
    path = block_file()

    database = block_files.parse_one(path)

    assert stat.S_IMODE(database.stat().st_mode) == block_files.READ_ONLY_MODE


def test_the_database_is_left_read_only_even_when_loading_fails(crawler, block_file):
    path = block_file()
    crawler('#!/bin/sh\nexit 1\n')
    database = block_files.database_for(path)
    block_files.create_database(database)

    with pytest.raises(RuntimeError):
        block_files.parse_one(path)

    assert stat.S_IMODE(database.stat().st_mode) == block_files.READ_ONLY_MODE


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


def test_recording_the_same_database_again_changes_nothing(crawler, block_file):
    path = block_file(blocks_in_file=((1, 0, 100),))
    database = block_files.parse_one(path)

    block_files.add_to_chain(database)

    assert _rows(paths.chain_db(), "SELECT count(*) FROM block")[0][0] == 1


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
