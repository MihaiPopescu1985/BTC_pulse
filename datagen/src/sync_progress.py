"""Where a long sync left off, so the next run resumes instead of restarting.

Parsing the chain takes hours, so each stage records how far it got: the last
``blk*.dat`` file turned into a database, the last database folded into the
day totals, the timestamp reached, and the last database exported into the
transaction-size dataset. A run reads these, skips what is already done, and
writes them back as it advances.

The file lives beside the databases it describes, which is why the pointers in
it are absolute paths: the record and the data it refers to sit on the same
drive and travel together.

**Writing is atomic.** The file is small but it is the only thing standing
between a resumed run and a full one. Written in place, an interrupted write
leaves it truncated -- and because it still exists, nothing restores the
defaults, so the next run cannot read it at all. Recovering means deleting it,
which means parsing every block again from the first. Writing a replacement
beside it and moving it into place means the file is either the old content or
the new one, never half of either. It also removes the need to make the file
writable first, since replacing a file needs permission on the directory rather
than on the file.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from datagen import paths

FILENAME = ".btc_query_config"

# Read-only, because this is a record of what happened rather than a setting to
# adjust. An atomic replacement does not need it writable.
FILE_MODE = 0o444

LAST_AMOUNT_DATABASE = "last_day_amount_db_parse"
LAST_AMOUNT_TIMESTAMP = "last_day_amount_datetime_parse"
LAST_DAT_FILE = "last_dat_file_parsed"
LAST_TX_SIZE_DATABASE = "last_tx_size_db_parsed"

PATH_FIELDS: tuple[str, ...] = (LAST_AMOUNT_DATABASE, LAST_DAT_FILE, LAST_TX_SIZE_DATABASE)
TIMESTAMP_FIELDS: tuple[str, ...] = (LAST_AMOUNT_TIMESTAMP,)

# The genesis block's timestamp: nothing on the chain is older, so it is where a
# first run starts counting from.
GENESIS_TIMESTAMP = 1231006505

FIRST_BLOCK_FILE = "blk00000"


def path() -> Path:
    """Location of the progress file."""
    return paths.database_dir() / FILENAME


def defaults() -> dict[str, Any]:
    """The starting point: nothing parsed yet, so begin at the first block file."""
    return {
        LAST_AMOUNT_DATABASE: str(paths.database_dir() / f"{FIRST_BLOCK_FILE}.db"),
        LAST_AMOUNT_TIMESTAMP: GENESIS_TIMESTAMP,
        LAST_DAT_FILE: str(paths.blocks_dir() / f"{FIRST_BLOCK_FILE}.dat"),
    }


def load() -> dict[str, Any]:
    """Read the recorded progress, or the defaults when there is none yet.

    Reading never writes: the file appears on the first ``save``. A sync that
    only reads can therefore run against a drive mounted read-only.

    Raises:
        ValueError: the file exists but cannot be understood. It is not
            replaced with the defaults, because that would silently restart the
            whole parse; the message says what the choice is.
    """
    progress_path = path()
    if not progress_path.is_file():
        return defaults()

    try:
        payload = json.loads(progress_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{progress_path} is not readable as JSON ({exc.msg} at line {exc.lineno}, "
            f"column {exc.colno}). It records how far the sync has got; deleting it "
            f"starts again from {FIRST_BLOCK_FILE}."
        ) from exc

    _validate(payload, where=str(progress_path))
    return payload


def save(progress: dict[str, Any]) -> None:
    """Record progress, replacing what was there in one step."""
    _validate(progress, where="the progress being saved")

    directory = paths.require_dir(paths.database_dir(), variable=paths.DATABASE_DIR_VARIABLE)
    target = directory / FILENAME
    replacement = directory / f"{FILENAME}.replacing"

    # A previous crash can have left one behind, read-only and so unwritable.
    replacement.unlink(missing_ok=True)
    replacement.write_text(json.dumps(progress), encoding="utf-8")
    os.chmod(replacement, FILE_MODE)
    os.replace(replacement, target)


def _validate(payload: Any, *, where: str) -> None:
    if not isinstance(payload, dict):
        raise ValueError(
            f"{where} must be a JSON object of progress pointers, "
            f"got {type(payload).__name__}."
        )

    for field in PATH_FIELDS:
        if field in payload and not isinstance(payload[field], str):
            raise ValueError(
                f"{where} field '{field}' must be a path as a string, "
                f"got {payload[field]!r}."
            )

    for field in TIMESTAMP_FIELDS:
        if field not in payload:
            continue
        value = payload[field]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(
                f"{where} field '{field}' must be a whole number of seconds, got {value!r}."
            )
        if value < 0:
            raise ValueError(
                f"{where} field '{field}' must not be negative, got {value!r}."
            )
