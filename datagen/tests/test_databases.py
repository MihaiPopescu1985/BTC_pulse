"""Tests for access to the generated databases, and for what needs processing.

Every test builds its own small SQLite files, so no real database is opened.
"""
from __future__ import annotations

import sqlite3
import stat

import pytest

from datagen import databases, paths
from datagen.databases import MAIN_CHAIN_JOIN

pytestmark = pytest.mark.usefixtures("temporary_database_dir")


@pytest.fixture
def chain_db(temporary_database_dir):
    """The main chain database, holding which blocks are canonical."""

    def _build(rows=((b"\x01", "blk00000.db"),)):
        connection = sqlite3.connect(paths.chain_db())
        with connection:
            connection.execute("CREATE TABLE main_chain (hash BLOB, db_file TEXT)")
            connection.executemany("INSERT INTO main_chain VALUES (?, ?)", rows)
        connection.close()
        return paths.chain_db()

    return _build


@pytest.fixture
def block_db(temporary_database_dir):
    """A per-file database, as the crawler writes one."""

    def _build(name="blk00000.db", rows=((b"\x01", 100),)):
        path = temporary_database_dir / name
        connection = sqlite3.connect(path)
        with connection:
            connection.execute("CREATE TABLE block (hash BLOB, size INTEGER)")
            connection.executemany("INSERT INTO block VALUES (?, ?)", rows)
        connection.close()
        return path

    return _build


# --- opening ----------------------------------------------------------------


def test_rows_come_back(block_db, chain_db):
    chain_db()
    path = block_db(rows=((b"\x01", 100), (b"\x02", 200)))

    with databases.open_read_only(path) as connection:
        assert connection.execute("SELECT sum(size) FROM block").fetchone()[0] == 300


def test_the_main_chain_is_attached(block_db, chain_db):
    chain_db(rows=((b"\x01", "blk00000.db"), (b"\x02", "blk00000.db")))
    path = block_db()

    with databases.open_read_only(path) as connection:
        assert connection.execute("SELECT count(*) FROM chain.main_chain").fetchone()[0] == 2


def test_temporary_tables_stay_in_memory(block_db, chain_db):
    """A sort over millions of rows must not write scratch files to the drive."""
    chain_db()
    path = block_db()

    with databases.open_read_only(path) as connection:
        assert connection.execute("PRAGMA temp_store").fetchone()[0] == 2  # 2 = MEMORY


def test_writing_is_refused(block_db, chain_db):
    chain_db()
    path = block_db()

    with databases.open_read_only(path) as connection:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("INSERT INTO block VALUES (x'03', 300)")


# --- closing ----------------------------------------------------------------


def test_the_connection_is_closed_afterwards(block_db, chain_db):
    chain_db()
    path = block_db()

    with databases.open_read_only(path) as connection:
        pass

    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")


def test_the_connection_is_closed_even_when_the_query_raises(block_db, chain_db):
    """The reason this is a context manager: one caller used to leak on error."""
    chain_db()
    path = block_db()
    escaped = None

    with pytest.raises(sqlite3.OperationalError):
        with databases.open_read_only(path) as connection:
            escaped = connection
            connection.execute("SELECT * FROM no_such_table")

    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        escaped.execute("SELECT 1")


# --- missing files ----------------------------------------------------------


def test_a_missing_database_is_named(temporary_database_dir, chain_db):
    chain_db()
    absent = temporary_database_dir / "blk99999.db"

    with pytest.raises(FileNotFoundError, match=f"database not found: {absent}"):
        with databases.open_read_only(absent):
            pass


def test_a_missing_main_chain_is_named(block_db):
    """SQLite reports this as "unable to open database file", without the path."""
    path = block_db()

    with pytest.raises(FileNotFoundError, match="main chain database not found"):
        with databases.open_read_only(path):
            pass


# --- the main-chain filter --------------------------------------------------


def test_the_join_keeps_only_canonical_blocks_of_this_file(block_db, chain_db):
    """Three ways a block must be excluded, in one query.

    b'\\x01' is canonical and recorded against this file, so it counts.
    b'\\x02' is an orphan: it is in the database but not in the main chain.
    b'\\x03' is canonical but was first stored in another file, so counting it
    here would count it twice.
    """
    chain_db(rows=((b"\x01", "blk00007.db"), (b"\x03", "blk00008.db")))
    path = block_db(
        name="blk00007.db",
        rows=((b"\x01", 100), (b"\x02", 200), (b"\x03", 400)),
    )

    with databases.open_read_only(path) as connection:
        total = connection.execute(
            f"SELECT sum(b.size) FROM block AS b {MAIN_CHAIN_JOIN}",
            {"db_file": path.name},
        ).fetchone()[0]

    assert total == 100, "only the canonical block first stored in this file counts"


def test_the_join_is_bound_by_the_database_file_name(block_db, chain_db):
    chain_db(rows=((b"\x01", "blk00007.db"),))
    path = block_db(name="blk00007.db", rows=((b"\x01", 100),))

    with databases.open_read_only(path) as connection:
        wrong_file = connection.execute(
            f"SELECT count(*) FROM block AS b {MAIN_CHAIN_JOIN}",
            {"db_file": "blk00009.db"},
        ).fetchone()[0]

    assert wrong_file == 0


# --- opening for writing ----------------------------------------------------


def test_a_new_database_is_created_and_left_read_only(temporary_database_dir):
    target = temporary_database_dir / "aggregated.db"

    with databases.open_writable(target) as connection:
        connection.executescript("CREATE TABLE t (n INTEGER);")
        connection.commit()

    assert stat.S_IMODE(target.stat().st_mode) == databases.READ_ONLY_MODE


def test_an_existing_read_only_database_can_be_written_again(temporary_database_dir):
    target = temporary_database_dir / "aggregated.db"
    with databases.open_writable(target) as connection:
        connection.executescript("CREATE TABLE t (n INTEGER);")
        connection.commit()

    with databases.open_writable(target) as connection:
        connection.execute("INSERT INTO t VALUES (1)")
        connection.commit()

    with databases.open_writable(target) as connection:
        assert connection.execute("SELECT n FROM t").fetchall() == [(1,)]


def test_a_failed_write_still_leaves_the_database_read_only(temporary_database_dir):
    """Otherwise one failed run leaves the file writable for everything after it."""
    target = temporary_database_dir / "aggregated.db"

    with pytest.raises(sqlite3.OperationalError):
        with databases.open_writable(target) as connection:
            connection.execute("SELECT * FROM no_such_table")

    assert stat.S_IMODE(target.stat().st_mode) == databases.READ_ONLY_MODE


def test_the_connection_is_closed_after_writing(temporary_database_dir):
    target = temporary_database_dir / "aggregated.db"

    with databases.open_writable(target) as connection:
        pass

    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")


def test_a_table_is_told_apart_from_a_view(temporary_database_dir):
    target = temporary_database_dir / "aggregated.db"

    with databases.open_writable(target) as connection:
        connection.executescript(
            "CREATE TABLE t (n INTEGER); CREATE VIEW v AS SELECT n FROM t;"
        )
        assert databases.has_table(connection, "t")
        assert not databases.has_table(connection, "v")
        assert not databases.has_table(connection, "absent")


# --- what needs processing --------------------------------------------------


def test_block_counts_come_from_the_main_chain(chain_db):
    chain_db(rows=((b"\x01", "blk00000.db"), (b"\x02", "blk00000.db"), (b"\x03", "blk00001.db")))

    assert databases.main_chain_block_counts() == {"blk00000.db": 2, "blk00001.db": 1}


def test_without_a_chain_nothing_can_be_aggregated():
    with pytest.raises(FileNotFoundError, match="main chain has to be resolved"):
        databases.main_chain_block_counts()


def test_an_unrecorded_database_needs_processing(block_db, chain_db):
    chain_db()
    path = block_db()

    assert databases.pending({}) == databases.Pending(todo=[(path, 1)], skipped=[])


def test_a_database_recorded_at_its_current_count_is_skipped(block_db, chain_db):
    chain_db()
    block_db()

    assert databases.pending({"blk00000.db": 1}) == databases.Pending(
        todo=[], skipped=["blk00000.db"]
    )


def test_a_changed_block_count_brings_a_database_back(block_db, chain_db):
    """Covers blocks arriving, blocks settling, and blocks leaving the chain."""
    chain_db(rows=((b"\x01", "blk00000.db"), (b"\x02", "blk00000.db")))
    path = block_db()

    assert databases.pending({"blk00000.db": 1}).todo == [(path, 2)]
    assert databases.pending({"blk00000.db": 3}).todo == [(path, 2)]


def test_a_database_with_nothing_on_the_main_chain_counts_as_zero(block_db, chain_db):
    chain_db(rows=((b"\x01", "blk00009.db"),))
    path = block_db()

    assert databases.pending({}).todo == [(path, 0)]
    assert databases.pending({"blk00000.db": 0}).skipped == ["blk00000.db"]


def test_only_block_databases_are_considered(block_db, chain_db):
    chain_db()
    block_db()

    work = databases.pending({})

    assert [path.name for path, _ in work.todo] == ["blk00000.db"]
    assert work.skipped == []


def test_the_databases_come_back_in_file_order(block_db, chain_db):
    chain_db(rows=((b"\x01", "blk00002.db"), (b"\x01", "blk00000.db")))
    block_db(name="blk00002.db")
    block_db(name="blk00000.db")

    assert [path.name for path, _ in databases.pending({}).todo] == [
        "blk00000.db",
        "blk00002.db",
    ]
