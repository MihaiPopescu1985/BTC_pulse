"""Tests for the range forecasts: the rule, what is never rewritten, and the file."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from datagen import daily_price, daily_range_forecast
from datagen.daily_range_forecast import CHANCES, FIRST_DAY, SCORED_FROM, Forecast, Kind

CALM, WILD = 1.01, 1.05


def day_after(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def candles(last: str, times=lambda day: CALM):
    """A candle for each day from 400 before the first forecast to `last`.

    `times` is how many times its lowest price a day's highest is.
    """
    start = date.fromisoformat(FIRST_DAY) - timedelta(days=400)
    count = (date.fromisoformat(last) - start).days + 1
    days = [(start + timedelta(days=at)).isoformat() for at in range(count)]
    return [
        {"timestamp": day, "open": 100.0, "high": 100.0 * times(day), "low": 100.0,
         "close": 100.0, "volume": 1.0}
        for day in days
    ]


def wild_from(first: str, until: str = "9999-12-31"):
    return lambda day: WILD if first <= day < until else CALM


@pytest.fixture
def files(tmp_path, write_json):
    """Publish from the candles given, into one file kept between calls."""
    path = tmp_path / "daily_range_forecast.json"

    def _publish(records):
        return daily_range_forecast.publish(path, write_json("price.json", json.dumps(records)))

    _publish.path = path
    return _publish


# --- the rule ---------------------------------------------------------------


def test_the_rule_is_the_one_that_was_accepted():
    """Changed by nobody, for as long as it is scored. A new idea is a new dataset."""
    assert CHANCES == {
        Kind(weekend=False, after_wild_weeks=True): 0.75,
        Kind(weekend=False, after_wild_weeks=False): 0.41,
        Kind(weekend=True, after_wild_weeks=True): 0.45,
        Kind(weekend=True, after_wild_weeks=False): 0.14,
    }
    assert (daily_range_forecast.USUAL_DAYS, daily_range_forecast.RECENT_DAYS) == (364, 14)
    assert (FIRST_DAY, SCORED_FROM) == ("2026-12-30", "2027-01-04")
    assert date.fromisoformat(SCORED_FROM).weekday() == 0


@pytest.mark.parametrize("wild, weekday, weekend", [
    (wild_from(day_after(FIRST_DAY, -8)), 0.75, 0.45),
    # Seven of the last fourteen days: the median is between the two, so above.
    (wild_from(day_after(FIRST_DAY, -7)), 0.75, 0.45),
    (wild_from(day_after(FIRST_DAY, -6)), 0.41, 0.14),
    (wild_from("9999-12-31"), 0.41, 0.14),
])
def test_the_chance_is_for_the_kind_of_day(wild, weekday, weekend):
    """The first day is a Wednesday, and the first Saturday is three days later."""
    first = daily_range_forecast.extended({}, candles(FIRST_DAY, wild))
    assert first == {FIRST_DAY: Forecast(weekday, None)}

    saturday = day_after(FIRST_DAY, 3)
    shifted = lambda day: wild(day_after(day, -3))
    assert daily_range_forecast.extended({}, candles(saturday, shifted))[saturday].chance == weekend


def test_the_usual_distance_looks_back_exactly_a_year_of_weeks():
    """Wild for 183 of the 364 days before is a wild usual; one day less is not."""
    today = FIRST_DAY
    for wild_days, further in ((183, False), (181, True)):
        # The wild days are the oldest of the year, and the day itself is between.
        first = day_after(today, -364)
        times = lambda day: (
            1.03 if day == today else WILD if first <= day < day_after(first, wild_days) else CALM
        )
        made = daily_range_forecast.extended({}, candles(day_after(today, 1), times))
        assert made[today].further is further


def test_a_day_is_not_used_for_its_own_chance():
    quiet = candles(FIRST_DAY)
    loud = candles(FIRST_DAY, wild_from(FIRST_DAY))
    assert daily_range_forecast.extended({}, quiet) == daily_range_forecast.extended({}, loud)


def test_a_day_that_travels_exactly_the_usual_distance_did_not_travel_further():
    made = daily_range_forecast.extended({}, candles(day_after(FIRST_DAY, 1)))
    assert made[FIRST_DAY].further is False


# --- day after day ----------------------------------------------------------


def test_the_day_in_progress_has_a_chance_and_no_result(files):
    tomorrow = day_after(FIRST_DAY, 1)
    assert files(candles(FIRST_DAY, wild_from(FIRST_DAY))) == {FIRST_DAY: Forecast(0.41, None)}
    assert files(candles(tomorrow, wild_from(FIRST_DAY))) == {
        FIRST_DAY: Forecast(0.41, True), tomorrow: Forecast(0.41, None),
    }


def test_running_every_day_or_once_gives_the_same(files):
    last = day_after(FIRST_DAY, 30)
    times = wild_from(day_after(FIRST_DAY, 5), day_after(FIRST_DAY, 20))
    for days in range(31):
        daily = files(candles(day_after(FIRST_DAY, days), times))
    assert daily == daily_range_forecast.extended({}, candles(last, times))
    assert {forecast.chance for forecast in daily.values()} == set(CHANCES.values())


def test_what_is_written_is_never_written_again(files):
    """Not even when the prices it came from are."""
    tomorrow, later = day_after(FIRST_DAY, 1), day_after(FIRST_DAY, 2)
    files(candles(tomorrow))
    changed = files(candles(later, wild_from("2000-01-01", FIRST_DAY)))

    assert changed[FIRST_DAY] == Forecast(0.41, False)
    assert changed[tomorrow].chance == 0.41
    assert daily_range_forecast.extended({}, candles(later, wild_from("2026-12-01")))[
        tomorrow].chance == 0.75, "the same prices give another chance when nothing is written"


def test_publishing_twice_leaves_the_same_bytes(files):
    files(candles(day_after(FIRST_DAY, 3)))
    before = files.path.read_bytes()
    files(candles(day_after(FIRST_DAY, 3)))
    assert files.path.read_bytes() == before


def test_prices_older_than_the_forecasts_change_nothing(files):
    """What a merge leaves when it brings newer forecasts than prices."""
    made = files(candles(day_after(FIRST_DAY, 3)))
    assert files(candles(day_after(FIRST_DAY, 1))) == made


def test_a_missing_candle_stops_it(files):
    gone = day_after(FIRST_DAY, -100)
    records = [one for one in candles(FIRST_DAY) if one["timestamp"] != gone]
    with pytest.raises(ValueError, match=f"no candle for 1 of them, the first on {gone}"):
        files(records)
    assert not files.path.exists()


def test_a_file_that_cannot_be_read_is_not_replaced(files):
    files.path.write_text("[{]")
    with pytest.raises(ValueError, match="Invalid JSON"):
        files(candles(FIRST_DAY))
    assert files.path.read_text() == "[{]"


# --- reading ----------------------------------------------------------------

ROW = {"date": FIRST_DAY, "chance": 0.41, "further": True}
NEXT = {"date": "2026-12-31", "chance": 0.75, "further": None}


@pytest.mark.parametrize("payload, message", [
    ({}, "must be a JSON array"),
    ([], "are empty"),
    ([[FIRST_DAY, 0.41, True]], "exactly the fields"),
    ([{**ROW, "extra": 1}], "exactly the fields"),
    ([{**ROW, "date": "2026-12-3"}], "must be normalized"),
    ([NEXT], "must be the day 2026-12-30"),
    ([ROW, {**NEXT, "date": "2027-01-01"}], "must be the day 2026-12-31"),
    ([ROW, ROW], "must be the day 2026-12-31"),
    ([{**ROW, "chance": 0.5}], "a chance the rule never gives"),
    ([{**ROW, "chance": True}], "must be a chance"),
    ([{**ROW, "further": 1}], "true, false or null"),
    ([{**ROW, "further": None}, NEXT], "does not say what it did"),
])
def test_a_row_that_cannot_be_read_raises(write_json, payload, message):
    path = write_json("daily_range_forecast.json", json.dumps(payload))
    with pytest.raises(ValueError, match=message):
        daily_range_forecast.load_forecasts(path)


def test_every_day_is_read(write_json):
    path = write_json("daily_range_forecast.json", json.dumps([ROW, NEXT]))
    assert daily_range_forecast.load_forecasts(path) == {
        FIRST_DAY: Forecast(0.41, True), "2026-12-31": Forecast(0.75, None),
    }


def test_a_missing_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="Daily range forecast file"):
        daily_range_forecast.load_forecasts(tmp_path / "absent.json")


# --- the published dataset --------------------------------------------------


def test_the_published_forecasts_are_what_the_rule_gives_on_the_published_prices():
    """Compared up to where the shorter of the two ends: a merge can bring one newer."""
    published = daily_range_forecast.load_forecasts()
    again = daily_range_forecast.extended({}, daily_price.load_records())
    both = [day for day in published if day in again]
    assert both
    for day in both:
        assert published[day].chance == again[day].chance, day
        if published[day].further is not None and again[day].further is not None:
            assert published[day].further == again[day].further, day
