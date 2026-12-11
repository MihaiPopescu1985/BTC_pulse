"""Field checks and file mechanics shared by the modules that read and write here.

Every dataset in this layer validates the same handful of things -- a UTC day
spelled ``YYYY-MM-DD``, a number that is really a number and really finite, a
count that is a non-negative integer -- so they are written once here. Three
readers each with their own copy is how two of them end up disagreeing about
what a valid day looks like. Reading and writing a published file is here for
the same reason.

The checks are pandas-free: a dataset can be verified without the analysis
stack, which is what lets the generator check what it writes.

Each function takes a ``where`` string naming the position in the payload, so
the message points at the offending value rather than at the file as a whole:

    validate_day(value, where="Entry 3", field="timestamp")
    -> "Entry 3 field 'timestamp' must match %Y-%m-%d; got '15-03-2013'."
"""
from __future__ import annotations

import json
import math
import os
from datetime import datetime
from pathlib import Path
from typing import Any

DAY_FORMAT = "%Y-%m-%d"

# A block hash as the node and the crawler both print it: the 32 bytes in
# display order, lower-case hexadecimal.
BLOCK_HASH_CHARACTERS = 64
_HEX_DIGITS = frozenset("0123456789abcdef")

# What a published dataset is indented by. Readable in a diff, which matters
# because these files are committed.
PUBLISH_INDENT = 4


def read_json_file(path: str | Path, *, what: str, object_pairs_hook=None) -> Any:
    """Read a JSON file, reporting a missing file and a parse error distinctly.

    ``what`` names the dataset in the messages, e.g. "Daily amounts file".
    ``object_pairs_hook`` is passed through to ``json.loads``; pass
    ``reject_duplicate_keys`` for a payload whose keys must be unique.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"{what} not found: {file_path}")

    try:
        return json.loads(
            file_path.read_text(encoding="utf-8"), object_pairs_hook=object_pairs_hook
        )
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in {file_path}: {exc.msg} at line {exc.lineno}, column {exc.colno}."
        ) from exc


def write_json_file(path: str | Path, payload: Any, *, indent: int = PUBLISH_INDENT) -> None:
    """Publish a dataset, replacing what was there in one step.

    The file is either the old content or the new one, never half of either.
    Writing in place truncates first, so an interrupted write leaves a dataset
    that its own reader refuses -- and these files are committed, so a truncated
    one reaches everything that reads the repository.
    """
    replace_atomically(Path(path), json.dumps(payload, indent=indent))


def replace_atomically(target: Path, text: str, *, mode: int | None = None) -> None:
    """Write ``text`` beside ``target`` and move it into place.

    Replacing a file needs permission on the directory rather than on the file,
    so this works even where the target is read-only, and the target is never
    seen partly written.
    """
    replacement = target.with_name(f"{target.name}.replacing")

    # A previous crash can have left one behind, possibly read-only and so
    # unwritable.
    replacement.unlink(missing_ok=True)
    replacement.write_text(text, encoding="utf-8")
    if mode is not None:
        os.chmod(replacement, mode)
    os.replace(replacement, target)


def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """``object_pairs_hook`` that refuses a repeated key instead of keeping the last.

    ``json.loads`` silently keeps the last value for a repeated key, so a file
    holding the same day twice with different numbers parses without complaint
    and one of the two values is lost without trace.
    """
    seen: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(f"Duplicate key '{key}' in the JSON object.")
        seen[key] = value
    return seen


def validate_day(value: Any, *, where: str, field: str | None = None) -> str:
    """Return ``value`` unchanged if it is a day spelled exactly ``YYYY-MM-DD``.

    Rejects a date that parses but is written differently, such as ``2020-1-1``,
    so the dataset's days stay directly comparable as strings.

    ``field`` names the column when the day sits in a record; leave it out when
    the day *is* the position, such as a key of a JSON object.
    """
    at = f"{where} field '{field}'" if field else where

    if not isinstance(value, str):
        raise ValueError(f"{at} must be a string in {DAY_FORMAT} format.")

    try:
        parsed = datetime.strptime(value, DAY_FORMAT)
    except ValueError as exc:
        raise ValueError(f"{at} must match {DAY_FORMAT}; got {value!r}.") from exc

    if parsed.strftime(DAY_FORMAT) != value:
        raise ValueError(f"{at} must be normalized as {DAY_FORMAT}; got {value!r}.")

    return value


def as_block_hash(value: Any, *, where: str) -> str:
    """A block hash, brought down to lower case.

    Upper case is accepted because a hash is the same hash either way, and a
    list of them may have been written by hand. Anything else is refused: a
    hash is compared as a string everywhere it is used, so a value that only
    looks like one would simply match nothing.
    """
    if not isinstance(value, str):
        raise ValueError(f"{where} must be a block hash, got {type(value).__name__}.")
    text = value.strip().lower()
    if len(text) != BLOCK_HASH_CHARACTERS or not set(text) <= _HEX_DIGITS:
        raise ValueError(
            f"{where} must be {BLOCK_HASH_CHARACTERS} hexadecimal characters; "
            f"got {value!r}."
        )
    return text


def as_finite_number(value: Any, *, where: str, requirement: str) -> float:
    """Reject anything that is not a real, finite number.

    ``json.loads`` accepts the non-standard ``NaN``, ``Infinity`` and
    ``-Infinity`` literals, so a dataset can carry them. They have to be caught
    here: a comparison against a NaN is always false, so a NaN slips through any
    ``value <= 0`` guard untouched. Booleans are rejected explicitly because
    ``True`` is an ``int`` in Python.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{where} must be {requirement}, got {value!r}.")
    numeric_value = float(value)
    if not math.isfinite(numeric_value):
        raise ValueError(f"{where} must be finite, got {value!r}.")
    return numeric_value


def as_positive_number(value: Any, *, where: str) -> float:
    """A finite number strictly greater than zero."""
    numeric_value = as_finite_number(value, where=where, requirement="a finite positive number")
    if numeric_value <= 0:
        raise ValueError(f"{where} must be greater than 0, got {value!r}.")
    return numeric_value


def as_non_negative_number(value: Any, *, where: str) -> float:
    """A finite number of zero or more."""
    numeric_value = as_finite_number(
        value, where=where, requirement="a finite non-negative number"
    )
    if numeric_value < 0:
        raise ValueError(f"{where} must be greater than or equal to 0, got {value!r}.")
    return numeric_value


def as_non_negative_count(value: Any, *, where: str) -> int:
    """A whole number of zero or more, for things that are counted.

    A float is refused even when it is integral: a count arriving as ``3.0``
    means the exporter changed shape, and that should be noticed rather than
    rounded away.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{where} must be a non-negative whole number, got {value!r}.")
    if value < 0:
        raise ValueError(f"{where} must be greater than or equal to 0, got {value!r}.")
    return value
