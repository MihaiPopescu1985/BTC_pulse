"""Tests for loading one block file into one database.

The crawler is a script the test writes, and a "block file" holds the text it
should print, so no real block file is needed.
"""
from __future__ import annotations

import sqlite3
import stat

import pytest

from datagen import block_database, paths
from datagen.block_database import Loaded

CAT = '#!/bin/sh\ncat "$1"\n'


def name(number: int) -> str:
    """A hash standing in for a real one, as the crawler spells it."""
    return f"X'{number:064X}'"


def block(number, prev=0, *, time=1231006505, bits=486604799, size=285, coinbase="04FFFF"):
    return (
        "insert into block (hash, prev_hash, time, bits, size, coinbase) values "
        f"({name(number)}, {name(prev)}, {time:020d}, {bits:020d}, {size:020d}, X'{coinbase}');\n"
    )


def tx(block_number, number, *, size=204, weight=816):
    return (
        "insert into tx (block_hash, hash, size, weight) values "
        f"({name(block_number)}, {name(number)}, {size:020d}, {weight:020d});\n"
    )


def out(tx_number, position=0, *, amount=5_000_000_000, script="51"):
    return (
        "insert into out (tx_hash, count, amount, pub_key) values "
        f"({name(tx_number)}, {position:020d}, {amount:020d}, X'{script}');\n"
    )


def spent(block_number, tx_number, position=0, *, prev=900, prev_position=1,
          amount=700, script="AB", height=9, coinbase=1):
    return (
        "insert into spent (block_hash, tx_hash, tx_index, input_index, "
        "prev_tx_hash, prev_vout, amount, pub_key, height, coinbase) values "
        f"({name(block_number)}, {name(tx_number)}, {1:020d}, {position:020d}, {name(prev)}, "
        f"{prev_position:020d}, {amount:020d}, X'{script}', {height:020d}, {coinbase:020d});\n"
    )


def undo(block_number):
    return f"update block set undo = 1 where hash = {name(block_number)};\n"


ONE_BLOCK = block(1) + tx(1, 10) + out(10)


@pytest.fixture
def crawler(monkeypatch, tmp_path):
    """Install a crawler. By default it prints what the block file holds."""
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))

    def install(script: str = CAT) -> None:
        paths.crawl_binary().write_text(script, encoding="utf-8")
        paths.crawl_binary().chmod(0o755)

    install()
    return install


@pytest.fixture
def load(crawler, tmp_path):
    """Load a block file holding the given text, always into the same database."""
    def _load(text: str) -> Loaded:
        dat_file = tmp_path / "blk00007.dat"
        dat_file.write_text(text, encoding="utf-8")
        return block_database.load(dat_file, tmp_path / "blk00007.db")

    return _load


@pytest.fixture
def rows(tmp_path):
    def _rows(query: str) -> list[tuple]:
        connection = sqlite3.connect(f"file:{tmp_path / 'blk00007.db'}?mode=ro", uri=True)
        try:
            return connection.execute(query).fetchall()
        finally:
            connection.close()

    return _rows


def raw(number: int) -> bytes:
    return number.to_bytes(32, "big")


# --- what is stored ---------------------------------------------------------


def test_every_field_ends_up_in_its_column(load, rows):
    loaded = load(
        block(1, 0, time=11, bits=12, size=13, coinbase="0102")
        + tx(1, 10, size=14, weight=15) + out(10, amount=16, script="51")
        + tx(1, 20) + out(20, 0) + out(20, 1, amount=17, script="52")
        + spent(1, 20, 0, prev=900, prev_position=18, amount=19, script="53", height=20, coinbase=0)
        + undo(1)
    )

    assert loaded == Loaded(blocks=1, blocks_without_undo=0, transactions=2)
    assert rows("SELECT * FROM block") == [(1, raw(1), raw(0), 11, 12, 13, b"\x01\x02", 1)]
    assert rows("SELECT * FROM tx")[0] == (1, 1, raw(10), 14, 15)
    assert rows("SELECT * FROM out") == [
        (1, 0, 16, b"\x51"), (2, 0, 5_000_000_000, b"\x51"), (2, 1, 17, b"\x52"),
    ]
    assert rows("SELECT * FROM spent") == [(2, 0, raw(900), 18, 19, b"\x53", 20, 0)]


def test_a_script_that_only_carries_data_is_dropped_and_its_amount_kept(load, rows):
    load(block(1) + tx(1, 10) + out(10, 0, amount=5, script="6A0401020304")
         + out(10, 1, script="") + out(10, 2, script="516A"))

    # An empty script is a real script, so it must not look like a dropped one.
    assert rows("SELECT position, amount, script FROM out") == [
        (0, 5, None), (1, 5_000_000_000, b""), (2, 5_000_000_000, b"\x51\x6a"),
    ]


def test_more_rows_than_one_batch(load, rows, monkeypatch):
    monkeypatch.setattr(block_database, "BATCH", 3)
    load(block(1) + tx(1, 10) + "".join(out(10, i) for i in range(10))
         + tx(1, 20) + out(20) + "".join(spent(1, 20, i) for i in range(7)) + undo(1))

    assert rows("SELECT count(*) FROM out") == [(11,)]
    assert rows("SELECT count(*) FROM spent") == [(7,)]


def test_a_hash_is_stored_with_the_first_block_it_was_seen_in(load, rows):
    """Two pairs of blocks in the real chain hold the same coinbase transaction."""
    loaded = load(block(1) + tx(1, 10) + out(10, amount=1)
                  + block(2, 1) + tx(2, 10) + out(10, amount=1) + tx(2, 20) + out(20))

    assert loaded.transactions == 2
    assert rows("SELECT block_id, hash FROM tx") == [(1, raw(10)), (2, raw(20))]
    assert rows("SELECT tx_id FROM out") == [(1,), (2,)]
    assert rows("SELECT * FROM shared") == [(1, 1), (1, 2)]


def test_a_block_that_is_in_the_file_twice_shares_nothing(load, rows):
    load(ONE_BLOCK + ONE_BLOCK)

    assert rows("SELECT * FROM shared") == []


# --- loading again ----------------------------------------------------------


CONTENTS = ("SELECT * FROM block", "SELECT * FROM tx", "SELECT * FROM out", "SELECT * FROM spent",
            "SELECT * FROM shared")


def test_loading_the_same_file_twice_changes_nothing(load, rows):
    text = (ONE_BLOCK + tx(1, 20) + out(20) + spent(1, 20) + undo(1)
            + block(2) + tx(2, 20) + out(20))
    first = load(text)
    before = [rows(query) for query in CONTENTS]

    assert load(text) == first
    assert [rows(query) for query in CONTENTS] == before


def test_blocks_added_to_the_file_are_added_to_the_database(load, rows):
    load(ONE_BLOCK)
    loaded = load(ONE_BLOCK + block(2, 1) + tx(2, 20) + out(20))

    assert (loaded.blocks, loaded.transactions) == (2, 2)
    assert rows("SELECT id, block_id, hash FROM tx") == [(1, 1, raw(10)), (2, 2, raw(20))]


def test_undo_data_that_arrives_later_is_added_to_a_stored_block(load, rows):
    text = ONE_BLOCK + tx(1, 20) + out(20)
    assert load(text).blocks_without_undo == 1
    assert load(text + spent(1, 20) + undo(1)).blocks_without_undo == 0
    assert rows("SELECT tx_id, amount FROM spent") == [(2, 700)]


# --- what must not be stored ------------------------------------------------


@pytest.mark.parametrize("text", [
    pytest.param(ONE_BLOCK + "insert into other (a) values (1);\n", id="another-table"),
    pytest.param(ONE_BLOCK.replace("bits, size", "size, bits"), id="columns-in-another-order"),
    pytest.param(ONE_BLOCK[:-20], id="line-cut-short"),
    pytest.param(ONE_BLOCK + "\n", id="empty-line"),
    pytest.param(tx(1, 10), id="transaction-before-its-block"),
    pytest.param(ONE_BLOCK + out(99), id="output-of-another-transaction"),
    pytest.param(ONE_BLOCK + spent(1, 99), id="spent-by-an-unknown-transaction"),
    pytest.param(ONE_BLOCK + undo(99), id="undo-of-an-unknown-block"),
    pytest.param(ONE_BLOCK.replace("X'51'", "'51'"), id="script-that-is-not-a-blob"),
    pytest.param(ONE_BLOCK.replace("X'51'", "X'51', 1"), id="too-many-values"),
])
def test_an_unexpected_line_stops_the_load_and_stores_nothing(load, text, tmp_path):
    with pytest.raises(RuntimeError, match="does not understand"):
        load(text)
    assert not (tmp_path / "blk00007.db").exists()


def test_a_crawler_that_fails_leaves_the_database_as_it_was(crawler, load, rows, tmp_path):
    load(ONE_BLOCK)
    crawler('#!/bin/sh\ncat "$1"\necho "bad block" >&2\nexit 3\n')

    with pytest.raises(RuntimeError, match=r"exit 3\): bad block"):
        load(ONE_BLOCK + block(2, 1) + tx(2, 20) + out(20))

    assert rows("SELECT count(*) FROM block") == [(1,)]
    assert stat.S_IMODE((tmp_path / "blk00007.db").stat().st_mode) == 0o444


def test_the_same_output_twice_is_an_error_and_not_a_choice(load):
    with pytest.raises(sqlite3.IntegrityError):
        load(ONE_BLOCK + out(10, amount=1))


def test_a_missing_crawler_says_where_it_was_looked_for(load):
    paths.crawl_binary().unlink()

    with pytest.raises(FileNotFoundError, match=paths.DATABASE_DIR_VARIABLE):
        load(ONE_BLOCK)


# --- the undo file and the database file ------------------------------------


def test_the_undo_file_is_used_when_it_is_there(crawler, load, tmp_path):
    crawler(f'#!/bin/sh\necho "$@" > {tmp_path}/arguments\ncat "$1"\n')
    dat_file, undo_file = tmp_path / "blk00007.dat", tmp_path / "rev00007.dat"

    load(ONE_BLOCK)
    assert (tmp_path / "arguments").read_text() == f"{dat_file} sql --details\n"

    undo_file.touch()
    load(ONE_BLOCK)
    assert (tmp_path / "arguments").read_text() == (
        f"{dat_file} sql --details --rev {undo_file} --rev-allow-orphans\n"
    )


def test_undo_records_that_fit_no_block_are_reported_and_not_fatal(crawler, load):
    orphan = "Rev record at byte 8 matches no block in the blk file."
    crawler(f'#!/bin/sh\ncat "$1"\necho "{orphan}" >&2\necho "Rev pairing: 0 of 1" >&2\n')

    loaded = load(ONE_BLOCK)

    assert loaded.unmatched_undo == (orphan,)
    assert loaded.blocks == 1


def test_the_undo_file_is_found_by_its_own_name_and_not_its_folder(tmp_path):
    dat_file = tmp_path / "blk-backup" / "blk00012.dat"

    assert block_database.undo_file_for(dat_file) == tmp_path / "blk-backup" / "rev00012.dat"


def test_the_database_is_left_read_only(load, tmp_path):
    load(ONE_BLOCK)

    assert stat.S_IMODE((tmp_path / "blk00007.db").stat().st_mode) == 0o444
