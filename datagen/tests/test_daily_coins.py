"""Tests for the daily coins dataset: read, validated and published."""
from __future__ import annotations

import json
import sqlite3

import pytest

from datagen import coins_database, daily_amounts, daily_coins, paths
from datagen.coins_database import DayCoins

VALID = [
    {"date": "2009-01-09", "created": 14, "spent": 0},
    {"date": "2009-01-12", "created": 5, "spent": 19},
]


@pytest.fixture
def coins_file(write_json):
    return lambda payload: write_json("daily_coins.json", json.dumps(payload))


@pytest.fixture
def stored(temporary_database_dir):
    """Put ``(database, day, created, spent)`` rows into the aggregation database."""
    def _write(rows):
        database = paths.coins_db()
        database.unlink(missing_ok=True)
        connection = sqlite3.connect(database)
        connection.executescript(coins_database.SCHEMA)
        connection.executemany("INSERT INTO db_days VALUES (?, ?, ?, ?)", rows)
        connection.commit()
        connection.close()

    return _write


# --- reading ----------------------------------------------------------------


def test_every_day_is_read(coins_file):
    """The second day spends everything there is, which is allowed."""
    assert daily_coins.load_coins(coins_file(VALID)) == {
        "2009-01-09": DayCoins(14, 0), "2009-01-12": DayCoins(5, 19),
    }


def test_a_missing_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="Daily coins file"):
        daily_coins.load_coins(tmp_path / "absent.json")


@pytest.mark.parametrize("payload, message", [
    ({}, "must be a JSON array"),
    ([], "is empty"),
    ([["2009-01-09", 14, 0]], "exactly the fields"),
    ([{"date": "2009-01-09", "created": 14}], "exactly the fields"),
    ([{**VALID[0], "extra": 1}], "exactly the fields"),
    ([{**VALID[0], "date": "2009-1-9"}], "must be normalized"),
    ([VALID[0], VALID[0]], "ascending order and not repeat"),
    ([VALID[0], {**VALID[0], "date": "2009-01-08"}], "ascending order"),
    ([{**VALID[0], "created": -1}], "greater than or equal to 0"),
    ([{**VALID[0], "created": 14.0}], "whole number"),
    ([{**VALID[0], "spent": None}], "whole number"),
])
def test_a_row_that_cannot_be_read_raises(coins_file, payload, message):
    with pytest.raises(ValueError, match=message):
        daily_coins.load_coins(coins_file(payload))


def test_more_coins_spent_than_ever_created_is_refused(coins_file):
    """What a missing stretch of days looks like, and no chain can do."""
    with pytest.raises(ValueError, match="'2009-01-12' 14 more coins are spent"):
        daily_coins.load_coins(coins_file(VALID[1:]))


# --- publishing -------------------------------------------------------------


def test_a_day_is_added_up_over_its_databases_and_in_order(stored, tmp_path):
    stored([("b", "2020-01-02", 1, 4), ("b", "2020-01-01", 2, 1), ("a", "2020-01-01", 5, 0)])
    path = tmp_path / "daily_coins.json"

    written = daily_coins.publish(path)

    assert json.loads(path.read_text()) == [
        {"date": "2020-01-01", "created": 7, "spent": 1},
        {"date": "2020-01-02", "created": 1, "spent": 4},
    ]
    assert daily_coins.load_coins(path) == written


def test_counts_the_reader_would_refuse_leave_the_previous_dataset(stored, tmp_path):
    stored([("a", "2020-01-01", 5, 0)])
    path = tmp_path / "daily_coins.json"
    daily_coins.publish(path)
    before = path.read_bytes()

    stored([("a", "2020-01-01", 5, 6)])
    with pytest.raises(ValueError, match="1 more coins are spent"):
        daily_coins.publish(path)

    assert path.read_bytes() == before


def test_publishing_without_an_aggregation_says_what_is_needed(temporary_database_dir, tmp_path):
    with pytest.raises(FileNotFoundError, match="have to be aggregated"):
        daily_coins.publish(tmp_path / "daily_coins.json")


# --- the published dataset --------------------------------------------------


def test_the_published_coins_have_every_day_the_amounts_have():
    """Both come from the same main chain, so a missing day is a truncated export.

    Compared up to where the coins end. The amounts can reach further: a block
    counts here only once its undo data is written, and a merge can bring newer
    amounts to a branch that has no newer coins.
    """
    coins = list(daily_coins.load_coins())
    amounts = [day for day in daily_amounts.load_days() if day <= coins[-1]]

    assert coins[:len(amounts)] == amounts
    assert len(coins) - len(amounts) <= 1, "the coins reach past the amounts"


def test_known_days_are_published_as_the_node_gives_them():
    """Checked against a node, output by output, on 2026-12-27."""
    coins = daily_coins.load_coins()

    assert coins["2009-01-03"] == DayCoins(0, 0), "the genesis coin can never be spent"
    assert coins["2017-12-22"] == DayCoins(1_051_050, 761_980)
