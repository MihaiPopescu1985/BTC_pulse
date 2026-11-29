"""Tests for the published daily-price reader.

No node, no databases, no network: every test builds its own JSON file.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from datagen import loaders

VALID_ROWS = [
    {
        "timestamp": "2020-01-02",
        "open": 7200.0,
        "high": 7250.5,
        "low": 7150.25,
        "close": 7210.1,
        "volume": 1234.5,
    },
    {
        "timestamp": "2020-01-01",
        "open": 7100.0,
        "high": 7180.0,
        "low": 7050.0,
        "close": 7160.0,
        "volume": 0.0,
    },
]


def _row(**overrides: object) -> dict:
    row = dict(VALID_ROWS[0])
    row.update(overrides)
    return row


@pytest.fixture
def price_file(write_json):
    """Write a payload (a Python object) to a temporary daily_price.json."""
    def _write(payload: object) -> Path:
        return write_json("daily_price.json", json.dumps(payload))

    return _write


# --- the happy path ---------------------------------------------------------


def test_loads_records_in_file_order(price_file):
    records = loaders.load_daily_price_records(price_file(VALID_ROWS))

    assert [row["timestamp"] for row in records] == ["2020-01-02", "2020-01-01"]
    assert records[1]["volume"] == 0.0, "zero volume is allowed"


def test_frame_is_sorted_and_indexed_by_timestamp(price_file):
    frame = loaders.load_daily_price_json(price_file(VALID_ROWS))

    assert frame.index.name == "timestamp"
    assert list(frame.index.strftime("%Y-%m-%d")) == ["2020-01-01", "2020-01-02"]
    assert list(frame.columns) == ["open", "high", "low", "close", "volume"]
    assert frame["close"].iloc[-1] == pytest.approx(7210.1)


def test_integer_values_become_floats(price_file):
    frame = loaders.load_daily_price_json(price_file([_row(open=7200, volume=5)]))

    assert frame["open"].iloc[0] == pytest.approx(7200.0)
    assert isinstance(frame["open"].iloc[0], float)


@pytest.mark.parametrize("accessor,column", [
    (loaders.load_daily_price_open, "open"),
    (loaders.load_daily_price_high, "high"),
    (loaders.load_daily_price_low, "low"),
    (loaders.load_daily_price_close, "close"),
    (loaders.load_daily_price_volume, "volume"),
])
def test_field_accessors_return_the_matching_column(price_file, accessor, column):
    path = price_file(VALID_ROWS)

    assert accessor(path).equals(loaders.load_daily_price_json(path)[column])


def test_timestamps_accessor_returns_the_sorted_index(price_file):
    index = loaders.load_daily_price_timestamps(price_file(VALID_ROWS))

    assert list(index.strftime("%Y-%m-%d")) == ["2020-01-01", "2020-01-02"]


# --- the file itself --------------------------------------------------------


def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="Daily price file not found"):
        loaders.load_daily_price_records(tmp_path / "absent.json")


def test_directory_in_place_of_a_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        loaders.load_daily_price_records(tmp_path)


def test_malformed_json_reports_the_position(write_json):
    path = write_json("daily_price.json", '[{"timestamp": "2020-01-01",}]')

    with pytest.raises(ValueError, match=r"Invalid JSON in .*line 1, column"):
        loaders.load_daily_price_records(path)


# --- payload shape ----------------------------------------------------------


def test_object_payload_is_rejected(price_file):
    with pytest.raises(ValueError, match="must be a JSON array of objects, got dict"):
        loaders.load_daily_price_records(price_file({"2020-01-01": 7200.0}))


def test_empty_payload_is_rejected(price_file):
    with pytest.raises(ValueError, match="is empty"):
        loaders.load_daily_price_records(price_file([]))


def test_non_object_entry_is_rejected(price_file):
    with pytest.raises(ValueError, match="Entry 1 must be a JSON object, got list"):
        loaders.load_daily_price_records(price_file([VALID_ROWS[0], [1, 2, 3]]))


@pytest.mark.parametrize("missing", ["timestamp", "open", "high", "low", "close", "volume"])
def test_missing_field_is_named(price_file, missing):
    row = _row()
    del row[missing]

    with pytest.raises(ValueError, match=f"missing required fields: {missing}"):
        loaders.load_daily_price_records(price_file([row]))


def test_duplicate_timestamp_is_rejected(price_file):
    with pytest.raises(ValueError, match="Duplicate timestamp '2020-01-02' found at entry 1"):
        loaders.load_daily_price_records(price_file([VALID_ROWS[0], _row()]))


# --- timestamps -------------------------------------------------------------


@pytest.mark.parametrize("value", ["01-01-2020", "2020/01/01", "2020-1-1", "20200101", ""])
def test_badly_formatted_timestamp_is_rejected(price_file, value):
    with pytest.raises(ValueError, match="field 'timestamp' must"):
        loaders.load_daily_price_records(price_file([_row(timestamp=value)]))


def test_timestamp_with_time_component_is_rejected(price_file):
    with pytest.raises(ValueError, match="field 'timestamp' must match"):
        loaders.load_daily_price_records(price_file([_row(timestamp="2020-01-01T00:00:00")]))


def test_non_string_timestamp_is_rejected(price_file):
    with pytest.raises(ValueError, match="field 'timestamp' must be a string"):
        loaders.load_daily_price_records(price_file([_row(timestamp=20200101)]))


def test_impossible_date_is_rejected(price_file):
    with pytest.raises(ValueError, match="field 'timestamp' must match"):
        loaders.load_daily_price_records(price_file([_row(timestamp="2020-02-30")]))


# --- numbers ----------------------------------------------------------------


@pytest.mark.parametrize("field", ["open", "high", "low", "close"])
def test_zero_price_is_rejected(price_file, field):
    with pytest.raises(ValueError, match=f"field '{field}' must be greater than 0"):
        loaders.load_daily_price_records(price_file([_row(**{field: 0})]))


@pytest.mark.parametrize("field", ["open", "high", "low", "close"])
def test_negative_price_is_rejected(price_file, field):
    with pytest.raises(ValueError, match=f"field '{field}' must be greater than 0"):
        loaders.load_daily_price_records(price_file([_row(**{field: -1.0})]))


def test_negative_volume_is_rejected(price_file):
    with pytest.raises(ValueError, match="field 'volume' must be greater than or equal to 0"):
        loaders.load_daily_price_records(price_file([_row(volume=-0.5)]))


@pytest.mark.parametrize("field", ["open", "high", "low", "close", "volume"])
def test_string_number_is_rejected(price_file, field):
    with pytest.raises(ValueError, match=f"field '{field}' must be a finite"):
        loaders.load_daily_price_records(price_file([_row(**{field: "7200.0"})]))


@pytest.mark.parametrize("field", ["open", "high", "low", "close", "volume"])
def test_null_is_rejected(price_file, field):
    with pytest.raises(ValueError, match=f"field '{field}' must be a finite"):
        loaders.load_daily_price_records(price_file([_row(**{field: None})]))


@pytest.mark.parametrize("field", ["open", "high", "low", "close", "volume"])
def test_boolean_is_rejected(price_file, field):
    """True is an int in Python, so without an explicit check it would pass."""
    with pytest.raises(ValueError, match=f"field '{field}' must be a finite"):
        loaders.load_daily_price_records(price_file([_row(**{field: True})]))


# --- non-finite values ------------------------------------------------------
#
# These pin behaviour that the implementation in statistics/src/data/loaders.py
# got wrong. json.loads accepts the non-standard NaN, Infinity and -Infinity
# literals, and the old guard used `pd.notna`, which calls infinity "not NA",
# and compared with `value <= 0`, which is always false against a NaN. So a NaN
# or infinite price passed validation and reached the models.


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
@pytest.mark.parametrize("field", ["open", "high", "low", "close", "volume"])
def test_non_finite_value_is_rejected(write_json, field, literal):
    row = {key: value for key, value in VALID_ROWS[0].items() if key != field}
    fields = ", ".join(f'"{key}": {json.dumps(value)}' for key, value in row.items())
    path = write_json("daily_price.json", f'[{{{fields}, "{field}": {literal}}}]')

    with pytest.raises(ValueError, match=f"field '{field}' must be"):
        loaders.load_daily_price_records(path)


def test_non_finite_value_is_reported_as_non_finite(write_json):
    """The message has to name the actual problem, not an unrelated bound."""
    path = write_json(
        "daily_price.json",
        '[{"timestamp": "2020-01-01", "open": 1.0, "high": 2.0, "low": 0.5,'
        ' "close": Infinity, "volume": 10.0}]',
    )

    with pytest.raises(ValueError, match="field 'close' must be finite, got inf"):
        loaders.load_daily_price_records(path)


# --- the published dataset --------------------------------------------------


def test_the_real_dataset_passes_validation():
    """The contract has to hold for the file actually in use."""
    from src.paths import DAILY_PRICE_JSON

    if not DAILY_PRICE_JSON.is_file():
        pytest.skip(f"{DAILY_PRICE_JSON} is not present")

    frame = loaders.load_daily_price_json(DAILY_PRICE_JSON)

    assert len(frame) > 3000, "the dataset starts in 2017; it should not be short"
    assert frame.index.is_monotonic_increasing
    assert frame.index.is_unique
    assert not frame.isna().to_numpy().any()
