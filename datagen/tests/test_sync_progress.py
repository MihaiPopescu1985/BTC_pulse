"""Tests for the resume record of a long sync.

Every test points the database directory at a temporary one, so the real
progress file is never read and never written.
"""
from __future__ import annotations

import json
import os
import stat

import pytest

from datagen import paths, sync_progress


@pytest.fixture(autouse=True)
def temporary_database_dir(monkeypatch, tmp_path):
    """Keep every test away from the real drive."""
    directory = tmp_path / "db"
    directory.mkdir()
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(directory))
    monkeypatch.setenv(paths.BLOCKS_DIR_VARIABLE, str(tmp_path / "blocks"))
    return directory


# --- where it lives ---------------------------------------------------------


def test_the_record_sits_beside_the_databases(temporary_database_dir):
    assert sync_progress.path() == temporary_database_dir / ".btc_query_config"


# --- the first run ----------------------------------------------------------


def test_with_no_record_the_defaults_start_at_the_first_block_file():
    progress = sync_progress.load()

    assert progress[sync_progress.LAST_AMOUNT_TIMESTAMP] == sync_progress.GENESIS_TIMESTAMP
    assert progress[sync_progress.LAST_DAT_FILE].endswith("blk00000.dat")
    assert progress[sync_progress.LAST_AMOUNT_DATABASE].endswith("blk00000.db")


def test_the_default_pointers_follow_the_configured_directories(temporary_database_dir):
    progress = sync_progress.load()

    assert progress[sync_progress.LAST_AMOUNT_DATABASE].startswith(str(temporary_database_dir))
    assert progress[sync_progress.LAST_DAT_FILE].startswith(str(paths.blocks_dir()))


def test_reading_does_not_create_the_file():
    """A read-only mount must be enough to read progress."""
    sync_progress.load()

    assert not sync_progress.path().exists()


# --- saving -----------------------------------------------------------------


def test_what_is_saved_is_what_comes_back():
    progress = {
        sync_progress.LAST_AMOUNT_DATABASE: "/db/blk00012.db",
        sync_progress.LAST_AMOUNT_TIMESTAMP: 1_700_000_000,
        sync_progress.LAST_DAT_FILE: "/blocks/blk05892.dat",
        sync_progress.LAST_TX_SIZE_DATABASE: "/db/blk05890.db",
    }

    sync_progress.save(progress)

    assert sync_progress.load() == progress


def test_the_saved_record_is_read_only():
    sync_progress.save(sync_progress.defaults())

    mode = stat.S_IMODE(sync_progress.path().stat().st_mode)
    assert mode == sync_progress.FILE_MODE, f"expected {oct(sync_progress.FILE_MODE)}, got {oct(mode)}"


def test_saving_twice_replaces_the_record_although_it_is_read_only():
    """Replacing a file needs permission on the directory, not on the file."""
    sync_progress.save({sync_progress.LAST_DAT_FILE: "/blocks/blk00001.dat"})
    sync_progress.save({sync_progress.LAST_DAT_FILE: "/blocks/blk00002.dat"})

    assert sync_progress.load()[sync_progress.LAST_DAT_FILE] == "/blocks/blk00002.dat"


def test_a_leftover_replacement_from_a_crash_does_not_block_a_save(temporary_database_dir):
    leftover = temporary_database_dir / ".btc_query_config.replacing"
    leftover.write_text("half a file", encoding="utf-8")
    os.chmod(leftover, 0o444)

    sync_progress.save(sync_progress.defaults())

    assert sync_progress.load()[sync_progress.LAST_AMOUNT_TIMESTAMP] == sync_progress.GENESIS_TIMESTAMP
    assert not leftover.exists(), "the replacement must be moved into place, not left behind"


def test_nothing_is_written_when_the_drive_is_not_there(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_DATABASE_DIR"):
        sync_progress.save(sync_progress.defaults())


def test_an_invalid_record_is_refused_before_anything_is_written():
    with pytest.raises(ValueError):
        sync_progress.save({sync_progress.LAST_AMOUNT_TIMESTAMP: "yesterday"})

    assert not sync_progress.path().exists()


# --- the stored format ------------------------------------------------------


def test_the_record_is_a_single_line_json_object():
    """The format is shared with whatever else reads this file, so it is pinned."""
    progress = sync_progress.defaults()
    progress[sync_progress.LAST_TX_SIZE_DATABASE] = "/db/blk05890.db"

    sync_progress.save(progress)
    written = sync_progress.path().read_text(encoding="utf-8")

    assert "\n" not in written
    assert json.loads(written) == progress
    assert list(json.loads(written)) == list(progress), "key order is preserved"


def test_an_unknown_field_is_carried_through_untouched():
    """Stages add their own pointers; none of them may drop another's."""
    progress = dict(sync_progress.defaults())
    progress["some_future_stage"] = "/db/blk00099.db"

    sync_progress.save(progress)

    assert sync_progress.load()["some_future_stage"] == "/db/blk00099.db"


# --- a record that cannot be read -------------------------------------------


def test_a_truncated_record_says_what_deleting_it_costs():
    """An interrupted write used to leave exactly this, and no way forward."""
    sync_progress.path().write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="starts again from blk00000"):
        sync_progress.load()


def test_a_record_that_is_not_an_object_is_refused():
    sync_progress.path().write_text('["blk00000.dat"]', encoding="utf-8")

    with pytest.raises(ValueError, match="must be a JSON object of progress pointers, got list"):
        sync_progress.load()


@pytest.mark.parametrize("value", [12, None, ["/db/blk1.db"], True])
def test_a_pointer_that_is_not_a_path_is_refused(value):
    sync_progress.path().write_text(
        json.dumps({sync_progress.LAST_DAT_FILE: value}), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="must be a path as a string"):
        sync_progress.load()


@pytest.mark.parametrize("value", ["1231006505", 1.5, None, True])
def test_a_timestamp_that_is_not_a_whole_number_is_refused(value):
    sync_progress.path().write_text(
        json.dumps({sync_progress.LAST_AMOUNT_TIMESTAMP: value}), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="must be a whole number of seconds"):
        sync_progress.load()


def test_a_negative_timestamp_is_refused():
    sync_progress.path().write_text(
        json.dumps({sync_progress.LAST_AMOUNT_TIMESTAMP: -1}), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="must not be negative"):
        sync_progress.load()
