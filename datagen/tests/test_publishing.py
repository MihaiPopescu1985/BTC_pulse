"""Tests for writing the published datasets.

No network and no real drive: the totals database is built by the test, and the
candle fetch is given a stand-in session.
"""
from __future__ import annotations

import json
import sqlite3

import pytest
import requests

from datagen import (
    amounts_database,
    binance_candles,
    daily_amounts,
    daily_price,
    daily_tx_size,
    paths,
    tx_size_database,
)
from datagen.validation import replace_atomically

from test_binance_candles import FakeSession, kline


@pytest.fixture(autouse=True)
def temporary_database_dir(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path / "db"))
    (tmp_path / "db").mkdir()
    return tmp_path / "db"


# --- the shared atomic write ------------------------------------------------


def test_a_replacement_leaves_no_leftover(tmp_path):
    target = tmp_path / "dataset.json"

    replace_atomically(target, '{"a": 1}')

    assert target.read_text() == '{"a": 1}'
    assert not (tmp_path / "dataset.json.replacing").exists(), (
        "the temporary file must be moved into place, not left beside it"
    )


def test_a_read_only_target_can_still_be_replaced(tmp_path):
    target = tmp_path / "dataset.json"
    replace_atomically(target, "first", mode=0o444)

    replace_atomically(target, "second", mode=0o444)

    assert target.read_text() == "second"


def test_a_leftover_replacement_does_not_block_a_write(tmp_path):
    target = tmp_path / "dataset.json"
    leftover = tmp_path / "dataset.json.replacing"
    leftover.write_text("half a file")
    leftover.chmod(0o444)

    replace_atomically(target, "whole")

    assert target.read_text() == "whole"
    assert not leftover.exists()


# --- daily_amounts ----------------------------------------------------------


@pytest.fixture
def totals(temporary_database_dir):
    """Put per-day subtotals into the aggregation database."""

    def _write(rows):
        amounts_database.ensure_schema()
        database = paths.amounts_db()
        database.chmod(0o666)
        connection = sqlite3.connect(database)
        try:
            connection.executemany(
                "INSERT INTO db_days (db_file, date, amount) VALUES (?, ?, ?)",
                [("blk00000.db", day, satoshi) for day, satoshi in rows],
            )
            connection.commit()
        finally:
            connection.close()
        database.chmod(0o444)

    return _write


def test_the_amounts_dataset_is_published_from_the_totals(totals, tmp_path):
    totals([("2020-01-02", 250_000_000), ("2020-01-01", 100_000_000)])
    path = tmp_path / "daily_amounts.json"

    written = daily_amounts.publish(path)

    assert written == {"2020-01-01": 1.0, "2020-01-02": 2.5}
    assert json.loads(path.read_text()) == {"2020-01-01": 1.0, "2020-01-02": 2.5}


def test_the_published_amounts_are_ordered_by_day(totals, tmp_path):
    totals([("2020-03-01", 100), ("2020-01-01", 100), ("2020-02-01", 100)])
    path = tmp_path / "daily_amounts.json"

    daily_amounts.publish(path)

    assert list(json.loads(path.read_text())) == ["2020-01-01", "2020-02-01", "2020-03-01"]


def test_what_is_published_is_what_the_amounts_reader_accepts(totals, tmp_path):
    totals([("2020-01-01", 100_000_000)])
    path = tmp_path / "daily_amounts.json"

    written = daily_amounts.publish(path)

    assert daily_amounts.load_totals(path) == written


def test_amounts_that_the_reader_would_refuse_are_never_published(totals, tmp_path):
    """A negative subtotal means something is wrong upstream, not in the file."""
    totals([("2020-01-01", -100)])
    path = tmp_path / "daily_amounts.json"

    with pytest.raises(ValueError, match="must be greater than or equal to 0"):
        daily_amounts.publish(path)

    assert not path.exists()


def test_a_failed_amounts_publish_leaves_the_previous_dataset(totals, tmp_path):
    totals([("2020-01-01", 100_000_000)])
    path = tmp_path / "daily_amounts.json"
    daily_amounts.publish(path)
    before = path.read_bytes()

    totals([("2020-01-02", -5)])
    with pytest.raises(ValueError):
        daily_amounts.publish(path)

    assert path.read_bytes() == before


def test_publishing_amounts_without_an_aggregation_says_what_is_needed(tmp_path):
    with pytest.raises(FileNotFoundError, match="have to be aggregated"):
        daily_amounts.publish(tmp_path / "daily_amounts.json")


# --- daily_price ------------------------------------------------------------


def test_a_missing_dataset_is_fetched_from_the_first_published_day(tmp_path):
    session = FakeSession([kline("2017-08-17")])
    path = tmp_path / "daily_price.json"

    written = daily_price.update(path, session=session)

    assert [record["timestamp"] for record in written] == ["2017-08-17"]
    assert session.calls[0]["params"]["startTime"] == binance_candles.day_to_epoch_ms(
        binance_candles.EARLIEST_BTCUSDT_DAY
    )


def test_an_existing_dataset_is_extended_from_the_day_it_ends_on(tmp_path):
    path = tmp_path / "daily_price.json"
    daily_price.update(path, session=FakeSession([kline("2020-01-01"), kline("2020-01-02")]))

    daily_price.update(path, session=FakeSession([kline("2020-01-02"), kline("2020-01-03")]))

    assert [r["timestamp"] for r in daily_price.load_records(path)] == [
        "2020-01-01", "2020-01-02", "2020-01-03",
    ]


def test_the_last_stored_candle_is_replaced_rather_than_duplicated(tmp_path):
    """It was still in progress when it was stored."""
    path = tmp_path / "daily_price.json"
    daily_price.update(path, session=FakeSession([kline("2020-01-01", close="100.0")]))

    daily_price.update(path, session=FakeSession([kline("2020-01-01", close="200.0")]))

    records = daily_price.load_records(path)
    assert len(records) == 1
    assert records[0]["close"] == 200.0


def test_earlier_records_are_left_exactly_as_they_were(tmp_path):
    path = tmp_path / "daily_price.json"
    daily_price.update(
        path,
        session=FakeSession([kline("2020-01-01", open_="7.5"), kline("2020-01-02")]),
    )
    first = daily_price.load_records(path)[0]

    daily_price.update(path, session=FakeSession([kline("2020-01-02"), kline("2020-01-03")]))

    assert daily_price.load_records(path)[0] == first


def test_the_result_is_ordered_by_day(tmp_path):
    path = tmp_path / "daily_price.json"

    written = daily_price.update(
        path, session=FakeSession([kline("2020-01-01"), kline("2020-01-02")])
    )

    days = [record["timestamp"] for record in written]
    assert days == sorted(days)


def test_an_unreadable_dataset_stops_the_update(tmp_path):
    """Treating it as absent would refetch years of candles without saying so."""
    path = tmp_path / "daily_price.json"
    path.write_text('[{"timestamp": "2020-01-01", "open": 0}]', encoding="utf-8")
    session = FakeSession([kline("2020-01-02")])

    with pytest.raises(ValueError, match="Delete it to fetch the whole dataset again"):
        daily_price.update(path, session=session)

    assert session.calls == [], "nothing is fetched until the file is understood"


def test_a_range_with_no_candles_leaves_the_dataset_alone(tmp_path):
    path = tmp_path / "daily_price.json"
    daily_price.update(path, session=FakeSession([kline("2020-01-01")]))
    before = path.read_bytes()

    result = daily_price.update(path, session=FakeSession([]))

    assert path.read_bytes() == before
    assert [r["timestamp"] for r in result] == ["2020-01-01"]


def test_a_failed_fetch_leaves_the_dataset_alone(tmp_path):
    path = tmp_path / "daily_price.json"
    daily_price.update(path, session=FakeSession([kline("2020-01-01")]))
    before = path.read_bytes()

    with pytest.raises(binance_candles.BinanceError):
        daily_price.update(
            path, session=FakeSession(requests.exceptions.ConnectionError("down"))
        )

    assert path.read_bytes() == before


def test_candles_the_reader_would_refuse_are_never_published(tmp_path):
    path = tmp_path / "daily_price.json"
    daily_price.update(path, session=FakeSession([kline("2020-01-01")]))
    before = path.read_bytes()

    with pytest.raises(binance_candles.BinanceError):
        daily_price.update(
            path, session=FakeSession([kline("2020-01-02", close="0")])
        )

    assert path.read_bytes() == before


def test_the_symbol_is_passed_through(tmp_path):
    session = FakeSession([kline("2020-01-01")])

    daily_price.update(tmp_path / "daily_price.json", symbol="ethusdt", session=session)

    assert session.calls[0]["params"]["symbol"] == "ETHUSDT"


# --- daily_tx_size ----------------------------------------------------------


@pytest.fixture
def band_counts(temporary_database_dir):
    """Put per-day band counts into the aggregation database."""

    def _write(rows):
        tx_size_database.ensure_schema()
        database = paths.tx_size_db()
        database.chmod(0o666)
        connection = sqlite3.connect(database)
        try:
            connection.execute("DELETE FROM db_days")
            connection.executemany(
                "INSERT INTO db_days (db_file, date, bucket, transactions) "
                "VALUES ('blk00000.db', ?, ?, ?)",
                rows,
            )
            connection.commit()
        finally:
            connection.close()
        database.chmod(0o444)

    return _write


def test_the_tx_size_dataset_starts_with_the_header(band_counts, tmp_path):
    band_counts([("2020-01-01", "1-10 BTC", 3)])
    path = tmp_path / "daily_tx_size.json"

    daily_tx_size.publish(path)

    assert json.loads(path.read_text())[0] == list(daily_tx_size.HEADER)


def test_bands_with_no_stored_count_are_published_as_zero(band_counts, tmp_path):
    band_counts([("2020-01-01", "1-10 BTC", 3)])
    path = tmp_path / "daily_tx_size.json"

    written = daily_tx_size.publish(path)

    assert written == {"2020-01-01": [0, 0, 0, 0, 3, 0, 0, 0]}


def test_counts_are_published_in_header_order(band_counts, tmp_path):
    band_counts(
        [("2020-01-01", "1000+ BTC", 7), ("2020-01-01", "0-0.001 BTC", 2)]
    )
    path = tmp_path / "daily_tx_size.json"

    written = daily_tx_size.publish(path)

    assert written == {"2020-01-01": [2, 0, 0, 0, 0, 0, 0, 7]}


def test_the_published_rows_are_ordered_by_day(band_counts, tmp_path):
    band_counts(
        [
            ("2020-03-01", "1-10 BTC", 1),
            ("2020-01-01", "1-10 BTC", 1),
            ("2020-02-01", "1-10 BTC", 1),
        ]
    )
    path = tmp_path / "daily_tx_size.json"

    daily_tx_size.publish(path)

    rows = json.loads(path.read_text())[1:]
    assert [row[0] for row in rows] == ["2020-01-01", "2020-02-01", "2020-03-01"]


def test_what_is_published_is_what_the_tx_size_reader_accepts(band_counts, tmp_path):
    band_counts([("2020-01-01", "1-10 BTC", 3), ("2020-01-02", "0-0.001 BTC", 1)])
    path = tmp_path / "daily_tx_size.json"

    written = daily_tx_size.publish(path)

    assert daily_tx_size.load_buckets(path) == written


def test_counts_that_the_reader_would_refuse_are_never_published(band_counts, tmp_path):
    """A negative count means something is wrong upstream, not in the file."""
    band_counts([("2020-01-01", "1-10 BTC", -3)])
    path = tmp_path / "daily_tx_size.json"

    with pytest.raises(ValueError, match="must be greater than or equal to 0"):
        daily_tx_size.publish(path)

    assert not path.exists()


def test_a_band_the_dataset_does_not_publish_stops_the_write(band_counts, tmp_path):
    """The bands changed since the aggregation was built, so it is out of date."""
    band_counts([("2020-01-01", "1-10 BTC", 3), ("2020-01-01", "5-6 BTC", 1)])
    path = tmp_path / "daily_tx_size.json"

    with pytest.raises(ValueError, match="not one of the published bands"):
        daily_tx_size.publish(path)

    assert not path.exists()


def test_a_failed_tx_size_publish_leaves_the_previous_dataset(band_counts, tmp_path):
    band_counts([("2020-01-01", "1-10 BTC", 3)])
    path = tmp_path / "daily_tx_size.json"
    daily_tx_size.publish(path)
    before = path.read_bytes()

    band_counts([("2020-01-02", "1-10 BTC", -1)])
    with pytest.raises(ValueError):
        daily_tx_size.publish(path)

    assert path.read_bytes() == before


def test_publishing_tx_sizes_without_an_aggregation_says_what_is_needed(tmp_path):
    with pytest.raises(FileNotFoundError, match="have to be aggregated"):
        daily_tx_size.publish(tmp_path / "daily_tx_size.json")
