"""Fetch BTC daily OHLCV candles from the Binance REST API.

This is the only sanctioned way to obtain the candles that ``daily_price.json``
is built from. What comes back is already in that dataset's record shape and has
already passed that dataset's validation, so the generator cannot publish a file
its own reader would reject:

    {
        "timestamp": "2017-08-17",
        "open": 4261.48,
        "high": 4485.39,
        "low": 4200.74,
        "close": 4285.08,
        "volume": 795.150377
    }

**The boundary speaks UTC days, not datetimes.** This is the whole reason the
module looks the way it does. ``datetime.timestamp()`` reads a naive datetime as
*local* time, so a date meant as UTC midnight turns into a request for a
different instant, shifted by the machine's offset -- and by a different amount
depending on whether daylight saving is in effect. Measured here (Europe,
UTC+2/+3): ``datetime(2017, 8, 17)`` asks Binance for 2017-08-16 21:00 UTC, and
the same code in winter asks for 22:00. On a machine west of UTC the shift goes
the other way, which is the dangerous direction: it pushes the start past the
open time of the very day that was meant to be refetched, so the most recent
candle silently stops being refreshed. Taking days as ``YYYY-MM-DD`` strings
removes the question -- there is no datetime at the boundary left to be naive --
and it matches how the dataset is keyed. It also keeps the request range
reproducible: the same arguments ask for the same candles on any machine, in any
season.

**A failed fetch raises.** A network error, an HTTP error, a body that is not
JSON, a response that is not an array of candles, or a candle that does not meet
the dataset contract all raise ``BinanceError``. None of them can be mistaken
for a successful fetch that found nothing, which is what makes the empty result
below meaningful. ``ValueError`` is reserved for bad arguments, so the two kinds
of failure stay distinguishable: ``ValueError`` means the call was wrong,
``BinanceError`` means the response was.

**An empty list means the requested range held no candles**, and nothing else.

Every request carries a timeout, so a stalled connection fails instead of
hanging a pipeline run indefinitely.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from datagen import daily_price
from datagen.validation import DAY_FORMAT, validate_day

BASE_URL = "https://api.binance.com/api/v3/klines"
DEFAULT_SYMBOL = "BTCUSDT"
DAILY_INTERVAL = "1d"

# BTCUSDT's first daily candle on Binance. Nothing earlier exists to fetch.
EARLIEST_BTCUSDT_DAY = "2017-08-17"

# The most candles Binance returns per request, so also the page size that tells
# us whether more remain.
MAX_CANDLES_PER_REQUEST = 1000

REQUEST_TIMEOUT_SECONDS = 30.0

# A kline is a 12-element array; these are the six leading fields used here.
OPEN_TIME_INDEX = 0
PRICE_INDEXES: tuple[tuple[str, int], ...] = (
    ("open", 1),
    ("high", 2),
    ("low", 3),
    ("close", 4),
    ("volume", 5),
)
MIN_KLINE_WIDTH = 6

_MILLISECONDS = 1000


class BinanceError(RuntimeError):
    """Binance could not be reached, or did not return usable daily candles."""


def fetch_daily_candles(
    symbol: str = DEFAULT_SYMBOL,
    *,
    start_day: str = EARLIEST_BTCUSDT_DAY,
    end_day: str | None = None,
    session: Any = None,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
) -> list[dict[str, Any]]:
    """Fetch daily candles for ``symbol`` from ``start_day`` to ``end_day``.

    Both days are inclusive and are UTC days spelled ``YYYY-MM-DD``. The candle
    of the current day is included and is still in progress, so a caller that
    stores it has to overwrite it on the next run rather than append beside it.

    Args:
        symbol: the Binance symbol, normalized to upper case.
        start_day: first UTC day to fetch, inclusive.
        end_day: last UTC day to fetch, inclusive. Defaults to today in UTC.
        session: a ``requests.Session`` to reuse. One is created and closed per
            call when this is omitted; passing one keeps the connection open
            across a long backfill, and lets a test supply a stand-in.
        timeout: seconds to wait for each request.

    Returns:
        Validated records in ascending day order, in the ``daily_price.json``
        record shape. Empty if the range holds no candles.

    Raises:
        ValueError: an argument is not a valid day, or the range is inverted.
        BinanceError: the request failed, or the response was not usable.
    """
    symbol = _normalized_symbol(symbol)
    start_day = validate_day(start_day, where="start_day")
    end_day = (
        validate_day(end_day, where="end_day") if end_day is not None else _today_utc()
    )
    if start_day > end_day:
        raise ValueError(
            f"start_day '{start_day}' is after end_day '{end_day}'; the range is empty."
        )

    owns_session = session is None
    http = requests.Session() if owns_session else session
    try:
        candles = _collect_candles(
            http,
            symbol=symbol,
            start_ms=day_to_epoch_ms(start_day),
            end_ms=day_to_epoch_ms(end_day),
            timeout=timeout,
        )
    finally:
        if owns_session:
            http.close()

    if not candles:
        return []

    _require_ascending_days(candles)
    try:
        return daily_price.validate_records(
            candles, source=f"the Binance response for {symbol}"
        )
    except ValueError as exc:
        raise BinanceError(
            f"Binance returned candles that are not usable as daily price records: {exc}"
        ) from exc


def day_to_epoch_ms(day: str) -> int:
    """Return the epoch milliseconds of ``day`` at 00:00:00 UTC."""
    midnight = datetime.strptime(day, DAY_FORMAT).replace(tzinfo=timezone.utc)
    return int(midnight.timestamp()) * _MILLISECONDS


def epoch_ms_to_day(epoch_ms: int) -> str:
    """Return the UTC day containing ``epoch_ms``, spelled ``YYYY-MM-DD``."""
    moment = datetime.fromtimestamp(epoch_ms // _MILLISECONDS, tz=timezone.utc)
    return moment.strftime(DAY_FORMAT)


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime(DAY_FORMAT)


def _normalized_symbol(symbol: Any) -> str:
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError(f"symbol must be a non-empty string, got {symbol!r}.")
    return symbol.strip().upper()


def _collect_candles(
    http: Any, *, symbol: str, start_ms: int, end_ms: int, timeout: float
) -> list[dict[str, Any]]:
    """Page through the API until the range is covered.

    Binance caps a response at ``MAX_CANDLES_PER_REQUEST``, so a full backfill
    takes several requests. The next page starts one millisecond after the last
    open time received, which is what keeps a candle from arriving twice.
    """
    records: list[dict[str, Any]] = []
    next_ms = start_ms

    while next_ms <= end_ms:
        klines = _request_page(
            http, symbol=symbol, start_ms=next_ms, end_ms=end_ms, timeout=timeout
        )
        if not klines:
            break

        for offset, kline in enumerate(klines):
            records.append(_record_from_kline(kline, index=len(records) + offset))

        last_open_ms = _open_time_ms(klines[-1], index=len(records) - 1)
        if last_open_ms >= end_ms or len(klines) < MAX_CANDLES_PER_REQUEST:
            break
        if last_open_ms < next_ms:
            # Cannot happen against the real API, and would loop forever if it
            # did: the next start would move backwards instead of forwards.
            raise BinanceError(
                f"Binance returned a page ending at {last_open_ms}, before the "
                f"requested start {next_ms}; paging cannot make progress."
            )
        next_ms = last_open_ms + 1

    return records


def _request_page(
    http: Any, *, symbol: str, start_ms: int, end_ms: int, timeout: float
) -> list[Any]:
    params = {
        "symbol": symbol,
        "interval": DAILY_INTERVAL,
        "startTime": start_ms,
        "endTime": end_ms,
        "limit": MAX_CANDLES_PER_REQUEST,
    }
    try:
        response = http.get(BASE_URL, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.exceptions.RequestException as exc:
        raise BinanceError(f"Binance request for {symbol} failed: {exc}") from exc
    except ValueError as exc:
        raise BinanceError(
            f"Binance returned a body that is not JSON for {symbol}: {exc}"
        ) from exc

    if not isinstance(payload, list):
        raise BinanceError(
            f"Binance returned {type(payload).__name__}, expected an array of "
            f"candles: {_abbreviated(payload)}"
        )
    return payload


def _record_from_kline(kline: Any, *, index: int) -> dict[str, Any]:
    if not isinstance(kline, (list, tuple)):
        raise BinanceError(
            f"Candle {index} must be an array, got {type(kline).__name__}."
        )
    if len(kline) < MIN_KLINE_WIDTH:
        raise BinanceError(
            f"Candle {index} holds {len(kline)} fields; at least "
            f"{MIN_KLINE_WIDTH} are needed to read a day of OHLCV."
        )

    record: dict[str, Any] = {
        "timestamp": epoch_ms_to_day(_open_time_ms(kline, index=index))
    }
    for field_name, position in PRICE_INDEXES:
        record[field_name] = _as_number(
            kline[position], where=f"Candle {index} field '{field_name}'"
        )
    return record


def _open_time_ms(kline: Any, *, index: int) -> int:
    open_time = kline[OPEN_TIME_INDEX]
    if isinstance(open_time, bool) or not isinstance(open_time, int):
        raise BinanceError(
            f"Candle {index} open time must be an integer number of "
            f"milliseconds, got {open_time!r}."
        )
    return open_time


def _as_number(value: Any, *, where: str) -> float:
    """Convert a Binance price field, which arrives as a decimal string.

    Only the conversion happens here; whether the number is positive, or finite
    at all, is the dataset contract's business and is checked by
    ``daily_price.validate_records``.
    """
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BinanceError(f"{where} must be a number, got {value!r}.")
    try:
        return float(value)
    except ValueError as exc:
        raise BinanceError(f"{where} is not a number: {value!r}.") from exc


def _require_ascending_days(records: list[dict[str, Any]]) -> None:
    previous_day: str | None = None
    for index, record in enumerate(records):
        day = record["timestamp"]
        if previous_day is not None and day <= previous_day:
            raise BinanceError(
                f"Candle {index} is dated '{day}', which does not come after the "
                f"previous candle's '{previous_day}'; candles must arrive in "
                f"ascending day order."
            )
        previous_day = day


def _abbreviated(value: Any, limit: int = 200) -> str:
    text = repr(value)
    return text if len(text) <= limit else f"{text[:limit]}..."
