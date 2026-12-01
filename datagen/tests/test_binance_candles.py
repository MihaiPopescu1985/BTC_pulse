"""Tests for the Binance daily candle fetch.

No network: every test supplies a stand-in session, and the two tests that would
otherwise reach out are the ones asserting that a bad argument is refused before
any request is made.
"""
from __future__ import annotations

import json
import os
import time

import pytest
import requests

from datagen import binance_candles, daily_price
from datagen.binance_candles import BinanceError, day_to_epoch_ms

FULL_PAGE = binance_candles.MAX_CANDLES_PER_REQUEST


def kline(
    day: str,
    *,
    open_="4261.48000000",
    high="4485.39000000",
    low="4200.74000000",
    close="4285.08000000",
    volume="795.15037700",
) -> list:
    """A kline shaped like the real one: 12 fields, prices as decimal strings."""
    open_ms = day_to_epoch_ms(day)
    return [
        open_ms, open_, high, low, close, volume,
        open_ms + 86_399_999, "3454770.05", 3427, "616.24", "2678216.40", "0",
    ]


def days_from(first_day: str, count: int) -> list[str]:
    start_ms = day_to_epoch_ms(first_day)
    return [
        binance_candles.epoch_ms_to_day(start_ms + index * 86_400_000)
        for index in range(count)
    ]


class FakeResponse:
    def __init__(self, payload=None, *, http_error=None, body_error=None):
        self._payload = payload
        self._http_error = http_error
        self._body_error = body_error

    def raise_for_status(self):
        if self._http_error is not None:
            raise self._http_error

    def json(self):
        if self._body_error is not None:
            raise self._body_error
        return self._payload


class FakeSession:
    """Hands back the configured pages in order, recording every call."""

    def __init__(self, *pages):
        self.pages = list(pages)
        self.calls: list[dict] = []
        self.closed = False

    def get(self, url, params=None, timeout=None):
        self.calls.append({"url": url, "params": params, "timeout": timeout})
        page = self.pages.pop(0) if self.pages else []
        if isinstance(page, BaseException):
            raise page
        if isinstance(page, FakeResponse):
            return page
        return FakeResponse(page)

    def close(self):
        self.closed = True


@pytest.fixture
def local_timezone():
    """Run a block under a chosen local timezone, then put the old one back."""
    original = os.environ.get("TZ")

    def _set(name: str) -> None:
        os.environ["TZ"] = name
        time.tzset()

    yield _set

    if original is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = original
    time.tzset()


# --- the happy path ---------------------------------------------------------


def test_a_candle_becomes_a_daily_price_record():
    session = FakeSession([kline("2017-08-17")])

    records = binance_candles.fetch_daily_candles(
        start_day="2017-08-17", end_day="2017-08-17", session=session
    )

    assert records == [
        {
            "timestamp": "2017-08-17",
            "open": 4261.48,
            "high": 4485.39,
            "low": 4200.74,
            "close": 4285.08,
            "volume": 795.150377,
        }
    ]


def test_decimal_strings_come_back_as_floats():
    session = FakeSession([kline("2020-01-01")])

    record = binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-01-01", session=session
    )[0]

    assert all(isinstance(record[field], float) for field in ("open", "high", "low", "close", "volume"))


def test_what_is_fetched_is_what_the_reader_accepts(tmp_path):
    """The point of validating here: the generator cannot write an unreadable file."""
    session = FakeSession([kline(day) for day in days_from("2020-01-01", 3)])

    records = binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-01-03", session=session
    )

    path = tmp_path / "daily_price.json"
    path.write_text(json.dumps(records, indent=4), encoding="utf-8")
    assert daily_price.load_records(path) == records


def test_the_symbol_is_normalized_and_sent():
    session = FakeSession([kline("2020-01-01")])

    binance_candles.fetch_daily_candles(
        "  btcusdt  ", start_day="2020-01-01", end_day="2020-01-01", session=session
    )

    assert session.calls[0]["params"]["symbol"] == "BTCUSDT"


def test_the_request_goes_to_the_klines_endpoint_with_a_daily_interval():
    session = FakeSession([kline("2020-01-01")])

    binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-01-01", session=session
    )

    assert session.calls[0]["url"] == binance_candles.BASE_URL
    assert session.calls[0]["params"]["interval"] == "1d"
    assert session.calls[0]["params"]["limit"] == FULL_PAGE


def test_every_request_carries_a_timeout():
    """Without one a stalled connection hangs the pipeline run forever."""
    session = FakeSession([kline(day) for day in days_from("2020-01-01", FULL_PAGE)],
                          [kline("2022-09-27")])

    binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2022-09-27", session=session, timeout=7.5
    )

    assert len(session.calls) == 2
    assert [call["timeout"] for call in session.calls] == [7.5, 7.5]


def test_the_default_timeout_is_finite():
    assert 0 < binance_candles.REQUEST_TIMEOUT_SECONDS < 120


# --- the UTC boundary -------------------------------------------------------


def test_the_range_is_asked_for_at_utc_midnight():
    """2017-08-17 means 2017-08-17T00:00:00Z, not an instant near it."""
    session = FakeSession([kline("2017-08-17")])

    binance_candles.fetch_daily_candles(
        start_day="2017-08-17", end_day="2017-08-17", session=session
    )

    params = session.calls[0]["params"]
    assert params["startTime"] == 1_502_928_000_000
    assert params["endTime"] == 1_502_928_000_000


@pytest.mark.parametrize(
    "timezone_name", ["UTC", "Europe/Bucharest", "America/New_York", "Pacific/Kiritimati"]
)
def test_the_requested_range_does_not_depend_on_the_local_timezone(
    local_timezone, timezone_name
):
    """The regression test for this module's reason to exist.

    Reading a day as local time makes the fetched range follow the machine's
    offset and its daylight saving, so the same arguments ask for different
    candles on different machines -- and west of UTC the start moves past the
    open time of the day that was meant to be refetched, which quietly stops the
    newest candle from ever being refreshed.
    """
    local_timezone(timezone_name)
    session = FakeSession([kline("2017-08-17")])

    binance_candles.fetch_daily_candles(
        start_day="2017-08-17", end_day="2017-08-17", session=session
    )

    assert session.calls[0]["params"]["startTime"] == 1_502_928_000_000


def test_a_candle_is_dated_by_its_utc_open_day(local_timezone):
    local_timezone("America/New_York")
    session = FakeSession([kline("2020-01-01")])

    records = binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-01-01", session=session
    )

    assert records[0]["timestamp"] == "2020-01-01"


def test_day_and_epoch_conversions_round_trip():
    for day in ("2009-01-03", "2017-08-17", "2020-02-29", "2026-12-01"):
        assert binance_candles.epoch_ms_to_day(day_to_epoch_ms(day)) == day


def test_the_end_day_defaults_to_today_in_utc():
    from datetime import datetime, timezone

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    session = FakeSession([kline(today)])

    records = binance_candles.fetch_daily_candles(start_day=today, session=session)

    assert session.calls[0]["params"]["endTime"] == day_to_epoch_ms(today)
    assert records[0]["timestamp"] == today, "today's candle is in progress but is kept"


# --- paging -----------------------------------------------------------------


def test_a_full_page_is_followed_by_another_request():
    first = days_from("2017-08-17", FULL_PAGE)
    session = FakeSession([kline(day) for day in first], [kline("2020-05-13")])

    records = binance_candles.fetch_daily_candles(
        start_day="2017-08-17", end_day="2020-05-13", session=session
    )

    assert len(session.calls) == 2
    assert len(records) == FULL_PAGE + 1


def test_the_next_page_starts_one_millisecond_after_the_last_open_time():
    first = days_from("2017-08-17", FULL_PAGE)
    session = FakeSession([kline(day) for day in first], [kline("2020-05-13")])

    binance_candles.fetch_daily_candles(
        start_day="2017-08-17", end_day="2020-05-13", session=session
    )

    assert session.calls[1]["params"]["startTime"] == day_to_epoch_ms(first[-1]) + 1


def test_no_candle_arrives_twice_across_pages():
    first = days_from("2017-08-17", FULL_PAGE)
    session = FakeSession([kline(day) for day in first], [kline("2020-05-13")])

    records = binance_candles.fetch_daily_candles(
        start_day="2017-08-17", end_day="2020-05-13", session=session
    )

    timestamps = [record["timestamp"] for record in records]
    assert len(timestamps) == len(set(timestamps))


def test_a_short_page_ends_the_paging():
    session = FakeSession([kline(day) for day in days_from("2020-01-01", 3)])

    binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-12-31", session=session
    )

    assert len(session.calls) == 1


def test_paging_stops_once_the_end_of_the_range_is_reached():
    days = days_from("2020-01-01", FULL_PAGE)
    session = FakeSession([kline(day) for day in days])

    binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day=days[-1], session=session
    )

    assert len(session.calls) == 1


def test_a_page_that_cannot_advance_raises_instead_of_looping():
    """Impossible against the real API, and an infinite loop if it happened."""
    stale = [kline(day) for day in days_from("2017-08-17", FULL_PAGE)]
    session = FakeSession(stale, stale, stale)

    with pytest.raises(BinanceError, match="paging cannot make progress"):
        binance_candles.fetch_daily_candles(
            start_day="2021-01-01", end_day="2026-01-01", session=session
        )


# --- an empty range ---------------------------------------------------------


def test_an_empty_response_returns_an_empty_list():
    session = FakeSession([])

    assert binance_candles.fetch_daily_candles(
        start_day="2030-01-01", end_day="2030-01-02", session=session
    ) == []


# --- failures ---------------------------------------------------------------


def test_a_network_error_raises():
    session = FakeSession(requests.exceptions.ConnectionError("no route to host"))

    with pytest.raises(BinanceError, match="Binance request for BTCUSDT failed"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_a_timeout_raises():
    session = FakeSession(requests.exceptions.Timeout("timed out"))

    with pytest.raises(BinanceError, match="failed"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_an_http_error_raises():
    session = FakeSession(
        FakeResponse(http_error=requests.exceptions.HTTPError("429 Too Many Requests"))
    )

    with pytest.raises(BinanceError, match="429 Too Many Requests"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_a_body_that_is_not_json_raises():
    session = FakeSession(FakeResponse(body_error=ValueError("Expecting value")))

    with pytest.raises(BinanceError, match="not JSON"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_an_error_object_in_place_of_candles_raises():
    """What Binance sends for a bad symbol, if it ever arrives with a 200."""
    session = FakeSession(FakeResponse({"code": -1121, "msg": "Invalid symbol."}))

    with pytest.raises(BinanceError, match="expected an array of candles"):
        binance_candles.fetch_daily_candles(
            "NOPEUSDT", start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_a_failed_fetch_is_never_mistaken_for_an_empty_range():
    """An empty list means the range held no candles, and only that."""
    session = FakeSession(requests.exceptions.ConnectionError("down"))

    with pytest.raises(BinanceError):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


# --- malformed candles ------------------------------------------------------


def test_a_candle_that_is_not_an_array_raises():
    session = FakeSession([{"openTime": 0}])

    with pytest.raises(BinanceError, match="Candle 0 must be an array, got dict"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_a_candle_with_too_few_fields_raises():
    session = FakeSession([[day_to_epoch_ms("2020-01-01"), "1", "2"]])

    with pytest.raises(BinanceError, match="holds 3 fields; at least 6 are needed"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


@pytest.mark.parametrize("open_time", ["1577836800000", None, 1.5, True])
def test_a_non_integer_open_time_raises(open_time):
    candle = kline("2020-01-01")
    candle[0] = open_time
    session = FakeSession([candle])

    with pytest.raises(BinanceError, match="open time must be an integer"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


@pytest.mark.parametrize("value", ["", "abc", "1,5"])
def test_an_unparsable_price_raises(value):
    session = FakeSession([kline("2020-01-01", open_=value)])

    with pytest.raises(BinanceError, match=r"Candle 0 field 'open' is not a number"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


@pytest.mark.parametrize("value", [None, [1.0], {"price": 1.0}, True])
def test_a_price_of_the_wrong_type_raises(value):
    session = FakeSession([kline("2020-01-01", high=value)])

    with pytest.raises(BinanceError, match=r"Candle 0 field 'high' must be a number"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


@pytest.mark.parametrize("value", ["0", "0.0", "-1"])
def test_a_non_positive_price_raises(value):
    """The dataset contract, enforced here so it cannot be written to the file."""
    session = FakeSession([kline("2020-01-01", close=value)])

    with pytest.raises(BinanceError, match="not usable as daily price records"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_a_negative_volume_raises():
    session = FakeSession([kline("2020-01-01", volume="-5")])

    with pytest.raises(BinanceError, match="not usable as daily price records"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_a_zero_volume_is_accepted():
    session = FakeSession([kline("2020-01-01", volume="0")])

    records = binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-01-01", session=session
    )

    assert records[0]["volume"] == 0.0


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_a_non_finite_price_raises(value):
    """float() accepts these spellings, so they have to be refused downstream."""
    session = FakeSession([kline("2020-01-01", low=value)])

    with pytest.raises(BinanceError, match="not usable as daily price records"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-01", session=session
        )


def test_a_repeated_day_raises():
    session = FakeSession([kline("2020-01-01"), kline("2020-01-01")])

    with pytest.raises(BinanceError, match="ascending day order"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-02", session=session
        )


def test_candles_out_of_order_raise():
    session = FakeSession([kline("2020-01-02"), kline("2020-01-01")])

    with pytest.raises(BinanceError, match="does not come after the previous candle"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-01-02", session=session
        )


# --- arguments --------------------------------------------------------------


@pytest.mark.parametrize("day", ["17-08-2017", "2017/08/17", "2017-8-17", "", "today"])
def test_a_badly_spelled_start_day_is_rejected(day):
    session = FakeSession([kline("2020-01-01")])

    with pytest.raises(ValueError, match="start_day must"):
        binance_candles.fetch_daily_candles(start_day=day, session=session)

    assert session.calls == [], "a bad argument must not reach the network"


def test_a_badly_spelled_end_day_is_rejected():
    session = FakeSession([kline("2020-01-01")])

    with pytest.raises(ValueError, match="end_day must"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-01", end_day="2020-13-01", session=session
        )

    assert session.calls == []


def test_an_inverted_range_is_rejected():
    session = FakeSession([kline("2020-01-01")])

    with pytest.raises(ValueError, match="is after end_day"):
        binance_candles.fetch_daily_candles(
            start_day="2020-01-02", end_day="2020-01-01", session=session
        )

    assert session.calls == []


@pytest.mark.parametrize("symbol", ["", "   ", None, 7])
def test_an_unusable_symbol_is_rejected(symbol):
    session = FakeSession([kline("2020-01-01")])

    with pytest.raises(ValueError, match="symbol must be a non-empty string"):
        binance_candles.fetch_daily_candles(
            symbol, start_day="2020-01-01", end_day="2020-01-01", session=session
        )

    assert session.calls == []


def test_a_single_day_range_is_allowed():
    session = FakeSession([kline("2020-01-01")])

    records = binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-01-01", session=session
    )

    assert len(records) == 1


# --- the session ------------------------------------------------------------


def test_a_supplied_session_is_left_open():
    """The caller owns it, and a backfill reuses it across pages."""
    session = FakeSession([kline("2020-01-01")])

    binance_candles.fetch_daily_candles(
        start_day="2020-01-01", end_day="2020-01-01", session=session
    )

    assert session.closed is False


def test_the_earliest_day_is_the_first_btcusdt_candle():
    assert binance_candles.EARLIEST_BTCUSDT_DAY == "2017-08-17"
    assert binance_candles.day_to_epoch_ms(binance_candles.EARLIEST_BTCUSDT_DAY) == 1_502_928_000_000
