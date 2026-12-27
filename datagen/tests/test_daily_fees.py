"""Tests for the daily fees dataset: read, validated and published."""
from __future__ import annotations

import json
import sqlite3

import pytest

from datagen import daily_amounts, daily_fees, fees_database, paths
from datagen.daily_fees import DayFees

VALID = [
    {"date": "2009-01-03", "fees": 0.0, "median_rate": None},
    {"date": "2009-01-12", "fees": 0, "median_rate": 0},
    {"date": "2020-01-01", "fees": 12.5, "median_rate": 1.25},
]


@pytest.fixture
def fees_file(write_json):
    return lambda payload: write_json("daily_fees.json", json.dumps(payload))


@pytest.fixture
def stored(temporary_database_dir):
    """Put ``(day, satoshi, median rate)`` rows into the aggregation database."""
    def _write(rows):
        database = paths.fees_db()
        database.unlink(missing_ok=True)
        connection = sqlite3.connect(database)
        connection.executescript(fees_database.SCHEMA)
        connection.executemany("INSERT INTO days VALUES (?, ?, ?)", rows)
        connection.commit()
        connection.close()

    return _write


# --- reading ----------------------------------------------------------------


def test_every_day_is_read(fees_file):
    assert daily_fees.load_fees(fees_file(VALID)) == {
        "2009-01-03": DayFees(0.0, None),
        "2009-01-12": DayFees(0.0, 0.0),
        "2020-01-01": DayFees(12.5, 1.25),
    }


def test_a_missing_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="Daily fees file"):
        daily_fees.load_fees(tmp_path / "absent.json")


@pytest.mark.parametrize("payload, message", [
    ({}, "must be a JSON array"),
    ([], "is empty"),
    ([["2020-01-01", 1, 1]], "exactly the fields"),
    ([{"date": "2020-01-01", "fees": 1}], "exactly the fields"),
    ([{**VALID[2], "extra": 1}], "exactly the fields"),
    ([{**VALID[2], "date": "2020-1-1"}], "must be normalized"),
    ([VALID[2], VALID[2]], "ascending order and not repeat"),
    ([VALID[2], VALID[0]], "ascending order"),
    ([{**VALID[2], "fees": -1}], "greater than or equal to 0"),
    ([{**VALID[2], "fees": None}], "finite non-negative number"),
    ([{**VALID[2], "median_rate": -1}], "greater than or equal to 0"),
    ([{**VALID[2], "median_rate": "1"}], "finite non-negative number"),
    ([{**VALID[2], "fees": float("nan")}], "must be finite"),
])
def test_a_row_that_cannot_be_read_raises(fees_file, payload, message):
    with pytest.raises(ValueError, match=message):
        daily_fees.load_fees(fees_file(payload))


def test_fees_without_a_median_are_refused(fees_file):
    """Null says nothing could pay a fee, so the two would contradict each other."""
    with pytest.raises(ValueError, match="no median_rate"):
        daily_fees.load_fees(fees_file([{**VALID[2], "median_rate": None}]))


# --- publishing -------------------------------------------------------------


def test_the_units_are_bitcoin_and_satoshi_per_virtual_byte(stored, tmp_path):
    stored([("2020-01-01", 149_594_647_734, 164.5)])
    path = tmp_path / "daily_fees.json"

    daily_fees.publish(path)

    assert json.loads(path.read_text()) == [
        {"date": "2020-01-01", "fees": 1495.94647734, "median_rate": 0.1645}
    ]


def test_no_median_stays_apart_from_a_median_of_zero(stored, tmp_path):
    stored([("2020-01-01", 0, None), ("2020-01-02", 0, 0)])
    path = tmp_path / "daily_fees.json"

    daily_fees.publish(path)

    assert [row["median_rate"] for row in json.loads(path.read_text())] == [None, 0]


def test_the_days_are_published_in_order_and_read_back(stored, tmp_path):
    stored([("2020-03-01", 1, 1), ("2020-01-01", 2, 1), ("2020-02-01", 3, 1)])
    path = tmp_path / "daily_fees.json"

    written = daily_fees.publish(path)

    assert list(written) == ["2020-01-01", "2020-02-01", "2020-03-01"]
    assert daily_fees.load_fees(path) == written


def test_fees_the_reader_would_refuse_leave_the_previous_dataset(stored, tmp_path):
    """Negative fees mean something is wrong upstream, not in the file."""
    stored([("2020-01-01", 1, 1)])
    path = tmp_path / "daily_fees.json"
    daily_fees.publish(path)
    before = path.read_bytes()

    stored([("2020-01-01", -1, 1)])
    with pytest.raises(ValueError, match="greater than or equal to 0"):
        daily_fees.publish(path)

    assert path.read_bytes() == before


def test_publishing_without_an_aggregation_says_what_is_needed(temporary_database_dir, tmp_path):
    with pytest.raises(FileNotFoundError, match="have to be aggregated"):
        daily_fees.publish(tmp_path / "daily_fees.json")


# --- the published dataset --------------------------------------------------


def test_the_published_fees_have_every_day_the_amounts_have():
    """Both come from the same main chain, so a missing day is a truncated export.

    Compared up to where the fees end. The amounts can reach further: a block's
    fees are known only once its undo data is written, and a merge can bring
    newer amounts to a branch that has no newer fees.
    """
    fees = list(daily_fees.load_fees())
    amounts = [day for day in daily_amounts.load_days() if day <= fees[-1]]

    assert fees[:len(amounts)] == amounts
    assert len(fees) - len(amounts) <= 1, "the fees reach past the amounts"


def test_known_days_are_published_as_the_node_gives_them():
    """Checked against a node, transaction by transaction, on 2026-12-27."""
    fees = daily_fees.load_fees()

    assert fees["2009-01-03"] == DayFees(0.0, None)
    assert fees["2017-12-22"] == DayFees(1495.94647734, 1000.0)
