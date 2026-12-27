"""Tests for resolving the main chain from stored parent links.

Each test writes its own chain database, using the schema the recording step
creates, so the shape under test is the real one.
"""
from __future__ import annotations

import sqlite3

import pytest

from datagen import chain_database, main_chain, paths


def block_hash(number: int) -> bytes:
    """A stand-in block hash. Zero is the parent of the genesis block."""
    return bytes(32) if number == 0 else number.to_bytes(32, "big")


@pytest.fixture(autouse=True)
def temporary_database_dir(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))
    return tmp_path


@pytest.fixture
def chain():
    """Write a chain database from (block, parent, file number) triples."""

    def _write(blocks, *, schema=True):
        connection = sqlite3.connect(paths.chain_db())
        try:
            if schema:
                connection.executescript(chain_database.SCHEMA)
                connection.executemany(
                    "INSERT INTO block (hash, prev_hash, time, db_file, undo) VALUES (?, ?, ?, ?, 1)",
                    [
                        (block_hash(b), block_hash(p), 1_000 + b, f"blk{f:05d}.db")
                        for b, p, f in blocks
                    ],
                )
            connection.commit()
        finally:
            connection.close()
        return paths.chain_db()

    return _write


def straight(length: int, file_number: int = 0):
    """A chain with no forks: 1 -> 2 -> ... -> length, all in one file."""
    return [(block, block - 1, file_number) for block in range(1, length + 1)]


def resolved():
    connection = sqlite3.connect(f"file:{paths.chain_db()}?mode=ro", uri=True)
    try:
        return connection.execute(
            "SELECT height, hash, db_file FROM main_chain ORDER BY height"
        ).fetchall()
    finally:
        connection.close()


# --- a chain with no complications ------------------------------------------


def test_heights_run_from_genesis(chain):
    chain(straight(10))

    main_chain.rebuild(min_confirmations=0, verbose=False)

    assert [height for height, _, _ in resolved()] == list(range(10))


def test_the_genesis_block_is_the_one_whose_parent_is_all_zeros(chain):
    chain(straight(3))

    main_chain.rebuild(min_confirmations=0, verbose=False)

    height, hash_value, _ = resolved()[0]
    assert height == 0
    assert hash_value == block_hash(1)


def test_each_block_keeps_the_file_it_came_from(chain):
    chain([(1, 0, 0), (2, 1, 0), (3, 2, 7)])

    main_chain.rebuild(min_confirmations=0, verbose=False)

    assert [file for _, _, file in resolved()] == ["blk00000.db", "blk00000.db", "blk00007.db"]


def test_rebuilding_again_gives_the_same_answer(chain):
    chain(straight(10))

    main_chain.rebuild(min_confirmations=2, verbose=False)
    first = resolved()
    main_chain.rebuild(min_confirmations=2, verbose=False)

    assert resolved() == first


# --- holding back the newest blocks -----------------------------------------


def test_the_last_confirmations_worth_of_blocks_are_left_out(chain):
    """Ten blocks are heights 0..9; holding six back leaves 0..3."""
    chain(straight(10))

    summary = main_chain.rebuild(min_confirmations=6, verbose=False)

    assert [height for height, _, _ in resolved()] == [0, 1, 2, 3]
    assert summary.tip_height == 9
    assert summary.top_height == 3


def test_a_chain_shorter_than_the_window_counts_nothing(chain):
    chain(straight(4))

    summary = main_chain.rebuild(min_confirmations=6, verbose=False)

    assert resolved() == []
    assert summary.stored == 4
    assert summary.counted == 0


@pytest.mark.parametrize("confirmations", [0, 1, 5])
def test_the_window_is_exactly_as_wide_as_asked(chain, confirmations):
    chain(straight(20))

    main_chain.rebuild(min_confirmations=confirmations, verbose=False)

    assert len(resolved()) == 20 - confirmations


# --- blocks that do not belong ----------------------------------------------


def test_a_stale_branch_is_left_out(chain):
    """Block 3 forks off block 1 and loses; the longer path wins."""
    chain([(1, 0, 0), (2, 1, 0), (4, 2, 0), (3, 1, 0)])

    main_chain.rebuild(min_confirmations=0, verbose=False)

    hashes = {hash_value for _, hash_value, _ in resolved()}
    assert block_hash(3) not in hashes
    assert hashes == {block_hash(1), block_hash(2), block_hash(4)}


def test_a_gap_truncates_the_chain_instead_of_guessing(chain):
    """Block 4's parent was never recorded, so it and its children wait."""
    chain([(1, 0, 0), (2, 1, 0), (5, 4, 0), (6, 5, 0)])

    summary = main_chain.rebuild(min_confirmations=0, verbose=False)

    assert [height for height, _, _ in resolved()] == [0, 1]
    assert summary.stored == 4
    assert summary.not_counted == 2


def test_blocks_past_a_gap_join_once_the_parent_arrives(chain):
    chain([(1, 0, 0), (2, 1, 0), (4, 3, 0)])
    main_chain.rebuild(min_confirmations=0, verbose=False)
    assert len(resolved()) == 2

    connection = sqlite3.connect(paths.chain_db())
    connection.execute(
        "INSERT INTO block (hash, prev_hash, time, db_file, undo) VALUES (?, ?, ?, ?, 1)",
        (block_hash(3), block_hash(2), 1_003, "blk00000.db"),
    )
    connection.commit()
    connection.close()

    main_chain.rebuild(min_confirmations=0, verbose=False)

    assert [height for height, _, _ in resolved()] == [0, 1, 2, 3]


def test_a_chain_with_no_genesis_block_resolves_to_nothing(chain):
    """Without the block whose parent is all zeros there is nowhere to start."""
    chain([(2, 1, 0), (3, 2, 0)])

    summary = main_chain.rebuild(min_confirmations=0, verbose=False)

    assert resolved() == []
    assert summary.stored == 2
    assert summary.tip_height is None


# --- choosing between equal branches ----------------------------------------


@pytest.mark.parametrize(
    "order",
    [
        [(1, 0, 0), (2, 1, 0), (3, 1, 0)],
        [(1, 0, 0), (3, 1, 0), (2, 1, 0)],
    ],
)
def test_two_branches_of_equal_height_resolve_the_same_way_either_way(chain, order):
    """The choice is arbitrary but has to be repeatable, whatever the row order."""
    chain(order)

    main_chain.rebuild(min_confirmations=0, verbose=False)

    assert [hash_value for _, hash_value, _ in resolved()] == [block_hash(1), block_hash(2)]


# --- what the result looks like ---------------------------------------------


def test_a_block_appears_only_once(chain):
    chain(straight(5))

    main_chain.rebuild(min_confirmations=0, verbose=False)

    connection = sqlite3.connect(f"file:{paths.chain_db()}?mode=ro", uri=True)
    try:
        indexes = {
            name for (name,) in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='main_chain'"
            )
        }
        distinct, total = connection.execute(
            "SELECT count(DISTINCT hash), count(*) FROM main_chain"
        ).fetchone()
    finally:
        connection.close()

    assert distinct == total
    assert "main_chain_hash" in indexes and "main_chain_file" in indexes


def test_the_summary_adds_up(chain):
    chain([(1, 0, 0), (2, 1, 0), (3, 1, 0)])

    summary = main_chain.rebuild(min_confirmations=0, verbose=False)

    assert summary.stored == 3
    assert summary.counted == 2
    assert summary.not_counted == 1


# --- a rebuild that cannot finish -------------------------------------------


def test_a_failed_rebuild_keeps_the_previous_answer(chain, monkeypatch):
    """Losing the old chain as well as the new one would be the worse outcome."""
    chain(straight(5))
    main_chain.rebuild(min_confirmations=0, verbose=False)
    before = resolved()

    monkeypatch.setattr(
        main_chain, "_rebuild_script",
        lambda confirmations: "BEGIN;\nDROP TABLE IF EXISTS main_chain;\n"
                              "CREATE TABLE main_chain AS SELECT * FROM nothing_here;\nCOMMIT;",
    )

    with pytest.raises(sqlite3.OperationalError):
        main_chain.rebuild(min_confirmations=0, verbose=False)

    assert resolved() == before


# --- nothing to work with ---------------------------------------------------


def test_a_missing_chain_database_says_what_is_needed_first():
    with pytest.raises(FileNotFoundError, match="Block files have to be parsed"):
        main_chain.rebuild(verbose=False)


def test_a_chain_database_without_the_block_table_is_reported(chain):
    chain([], schema=False)

    with pytest.raises(FileNotFoundError, match="holds no 'block' table"):
        main_chain.rebuild(verbose=False)


def test_an_empty_block_table_resolves_to_nothing(chain):
    chain([])

    summary = main_chain.rebuild(verbose=False)

    assert summary == main_chain.Summary(stored=0, counted=0, top_height=None, tip_height=None)


def test_an_empty_chain_is_described_without_a_missing_number(chain, capsys):
    chain([])

    main_chain.rebuild()

    printed = capsys.readouterr().out
    assert "None" not in printed
    assert "no blocks counted" in printed


# --- the confirmation argument ----------------------------------------------


def test_a_negative_window_is_refused(chain):
    chain(straight(3))

    with pytest.raises(ValueError, match="would include blocks past the tip"):
        main_chain.rebuild(min_confirmations=-1, verbose=False)


@pytest.mark.parametrize("value", ["6", 6.0, None, True])
def test_a_window_that_is_not_a_whole_number_is_refused(chain, value):
    chain(straight(3))

    with pytest.raises(ValueError, match="must be a whole number of blocks"):
        main_chain.rebuild(min_confirmations=value, verbose=False)


def test_the_default_window_is_the_bitcoin_convention():
    assert main_chain.MIN_CONFIRMATIONS == 6


# --- reporting --------------------------------------------------------------


def test_the_counts_are_reported(chain, capsys):
    chain(straight(10))

    main_chain.rebuild(min_confirmations=6)

    printed = capsys.readouterr().out
    assert "4 blocks (height 0..3, tip 9)" in printed
    assert "10 blocks stored" in printed


def test_nothing_is_printed_when_not_asked(chain, capsys):
    chain(straight(10))

    main_chain.rebuild(min_confirmations=6, verbose=False)

    assert capsys.readouterr().out == ""
