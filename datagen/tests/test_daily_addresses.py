"""Tests for the daily addresses dataset: read, validated and published."""
from __future__ import annotations

import json
import sqlite3

import pytest

from datagen import balances_database, daily_addresses, daily_amounts, daily_coins, paths
from datagen.daily_addresses import HEADER, DayAddresses
from datagen.daily_tx_size import BUCKET_LABELS

HEAD = list(HEADER)
# Three addresses with 6 BTC between them, and one with 2000.
FIRST = ["2020-01-01", 0, 0, 0, 0, 3, 0, 0, 1, 0, 0, 0, 0, 6.0, 0, 0, 2000.00000001]
SECOND = ["2020-01-03", 2, *[0] * 7, 0.00000002, *[0] * 7]


def changed(position, value):
    row = list(FIRST)
    row[position] = value
    return row


@pytest.fixture
def addresses_file(write_json):
    return lambda payload: write_json("daily_addresses.json", json.dumps(payload))


@pytest.fixture
def stored(temporary_database_dir):
    """Put ``(day, {band: (addresses, satoshi)})`` into the balances database."""
    def _write(days, labels=BUCKET_LABELS):
        database = paths.balances_db()
        database.unlink(missing_ok=True)
        connection = sqlite3.connect(database)
        connection.executescript(balances_database.SCHEMA)
        connection.executemany(
            "INSERT INTO days VALUES (?, ?, ?, ?)",
            [(day, label, *bands.get(label, (0, 0))) for day, bands in days for label in labels],
        )
        connection.commit()
        connection.close()

    return _write


# --- reading ----------------------------------------------------------------


def test_every_day_is_read(addresses_file):
    assert daily_addresses.load_addresses(addresses_file([HEAD, FIRST, SECOND])) == {
        "2020-01-01": DayAddresses(FIRST[1:9], FIRST[9:]),
        "2020-01-03": DayAddresses(SECOND[1:9], SECOND[9:]),
    }


def test_the_header_says_what_every_column_is():
    assert HEAD[0] == "date"
    assert HEAD[5] == "addresses with 1-10 BTC"
    assert HEAD[13] == "bitcoin in addresses with 1-10 BTC"
    assert len(set(HEAD)) == 17


def test_a_missing_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="Daily addresses file"):
        daily_addresses.load_addresses(tmp_path / "absent.json")


@pytest.mark.parametrize("payload, message", [
    ({}, "must be a JSON array"),
    ([], "must start with the header"),
    ([FIRST], "must start with the header"),
    ([HEAD], "no rows"),
    ([HEAD, FIRST[:-1]], "array of 17 values"),
    ([HEAD, {"date": "2020-01-01"}], "array of 17 values"),
    ([HEAD, changed(0, "2020-1-1")], "must be normalized"),
    ([HEAD, FIRST, FIRST], "ascending order and not repeat"),
    ([HEAD, SECOND, FIRST], "ascending order"),
    ([HEAD, changed(5, -3)], "addresses with 1-10 BTC must be greater than or equal to 0"),
    ([HEAD, changed(5, 3.0)], "whole number"),
    ([HEAD, changed(13, None)], "bitcoin in addresses with 1-10 BTC must be a finite"),
    ([HEAD, changed(13, float("nan"))], "finite"),
])
def test_a_row_that_cannot_be_read_raises(addresses_file, payload, message):
    with pytest.raises(ValueError, match=message):
        daily_addresses.load_addresses(addresses_file(payload))


@pytest.mark.parametrize("addresses, bitcoin", [
    (3, 2.99999999),   # less than 1 each
    (3, 30.0),         # 10 each, and that is the next band
    (0, 6.0),          # held by nobody
    (3, 0),
])
def test_a_band_that_cannot_hold_what_it_says_is_refused(addresses_file, addresses, bitcoin):
    """What two columns in each other's place look like."""
    row = changed(5, addresses)
    row[13] = bitcoin
    with pytest.raises(ValueError, match=f"{addresses} addresses with 1-10 BTC that hold"):
        daily_addresses.load_addresses(addresses_file([HEAD, row]))


@pytest.mark.parametrize("bitcoin", [3.0, 29.99999997])
def test_a_band_may_hold_its_least_and_its_most(addresses_file, bitcoin):
    daily_addresses.load_addresses(addresses_file([HEAD, changed(13, bitcoin)]))


def test_an_address_of_the_first_band_holds_at_least_a_satoshi(addresses_file):
    row = ["2020-01-01", 2, *[0] * 7, 0.00000001, *[0] * 7]
    with pytest.raises(ValueError, match="2 addresses with 0-0.001 BTC"):
        daily_addresses.load_addresses(addresses_file([HEAD, row]))


# --- publishing -------------------------------------------------------------


def test_the_days_are_published_in_order_and_in_btc(stored, tmp_path):
    stored([
        ("2020-01-03", {"0-0.001 BTC": (2, 2)}),
        ("2020-01-01", {"1-10 BTC": (3, 600_000_000), "1000+ BTC": (1, 200_000_000_001)}),
    ])
    path = tmp_path / "daily_addresses.json"

    written = daily_addresses.publish(path)

    assert json.loads(path.read_text()) == [HEAD, FIRST, SECOND]
    assert daily_addresses.load_addresses(path) == written


def test_every_satoshi_survives_being_written_in_btc(stored, tmp_path):
    """More than there will ever be, in one band."""
    satoshi = 2_099_999_999_999_999
    stored([("2020-01-01", {"1000+ BTC": (1, satoshi)})])

    written = daily_addresses.publish(tmp_path / "daily_addresses.json")

    assert round(written["2020-01-01"].bitcoin[-1] * 100_000_000) == satoshi


def test_figures_the_reader_would_refuse_leave_the_previous_dataset(stored, tmp_path):
    stored([("2020-01-01", {"1-10 BTC": (3, 600_000_000)})])
    path = tmp_path / "daily_addresses.json"
    daily_addresses.publish(path)
    before = path.read_bytes()

    stored([("2020-01-01", {"1-10 BTC": (7, 600_000_000)})])
    with pytest.raises(ValueError, match="not possible"):
        daily_addresses.publish(path)

    assert path.read_bytes() == before


@pytest.mark.parametrize("labels", [BUCKET_LABELS[:-1], (*BUCKET_LABELS, "a new band")])
def test_a_database_with_other_bands_is_refused(stored, tmp_path, labels):
    stored([("2020-01-01", {})], labels)
    with pytest.raises(ValueError, match="has to be built again"):
        daily_addresses.publish(tmp_path / "daily_addresses.json")


def test_publishing_without_the_balances_says_what_is_needed(temporary_database_dir, tmp_path):
    with pytest.raises(FileNotFoundError, match="have to be worked out"):
        daily_addresses.publish(tmp_path / "daily_addresses.json")


# --- the published dataset --------------------------------------------------


@pytest.fixture(scope="module")
def published():
    return daily_addresses.load_addresses()


def test_the_published_addresses_have_every_day_the_amounts_have(published):
    """Both come from the same main chain, so a missing day is a truncated export.

    Compared up to where the addresses end. The amounts can reach further: a
    block counts here only once its undo data is written, and a merge can bring
    newer amounts to a branch that has no newer addresses.
    """
    days = list(published)
    amounts = [day for day in daily_amounts.load_days() if day <= days[-1]]

    assert days[:len(amounts)] == amounts
    assert len(days) - len(amounts) <= 1, "the addresses reach past the amounts"


def test_there_are_never_more_addresses_than_coins(published):
    """An address that holds something holds at least one coin.

    The two datasets put a block that states an earlier day than the one before
    it on different days, so a day is compared with the most coins around it.
    """
    existing, left = {}, 0
    for day, coins in daily_coins.load_coins().items():
        left += coins.created - coins.spent
        existing[day] = left
    days = [day for day in published if day in existing]
    for index, day in enumerate(days):
        around = max(existing[other] for other in days[max(0, index - 1):index + 2])
        assert sum(published[day].addresses) <= around, day


def test_a_settled_day_stays_as_it_was_checked(published):
    """The bitcoin of this day equals the coin-age database to the satoshi, on 2026-12-28."""
    day = published["2013-01-01"]

    assert sum(day.addresses) == 1_083_023
    assert (day.addresses[-1], day.bitcoin[-1]) == (1_257, 4_703_567.07379575)
