"""Tests for the second range forecasts: the rule, and that its file keeps the promises.

What both rules share is tested through the first one. Here it is only held that
this one goes through the same code, into a file of its own.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta

import pytest

from datagen import daily_price, daily_range_forecast, daily_range_forecast_2, fixed_rules
from datagen.daily_range_forecast_2 import FIRST_DAY, SCORED_FROM, WEIGHTS, extended
from datagen.fixed_rules import Forecast

USUAL = 0.02


def day_after(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def candles(last: str, distance=lambda back: USUAL):
    """A candle for each of the 400 days to `last`, by how many days before it."""
    return [
        {"timestamp": day_after(last, -back), "open": 100.0, "low": 100.0, "close": 100.0,
         "high": 100.0 * math.exp(distance(back)), "volume": 1.0}
        for back in range(400, -1, -1)
    ]


def chance(last: str, distance=lambda back: USUAL) -> float:
    """What the rule gives `last`, with nothing known before it."""
    records = candles(last, distance)
    rule = daily_range_forecast_2.RULE._replace(first_day=last)
    return fixed_rules.extended(rule, {}, records)[last].chance


def test_the_rule_is_the_one_that_was_accepted():
    """Changed by nobody, for as long as it is scored. A new idea is a new dataset."""
    assert (daily_range_forecast_2.START, daily_range_forecast_2.WEEKEND) == (0.40, -1.42)
    assert WEIGHTS == {1: 0.49, 7: 1.89, 28: 0.69}
    assert (fixed_rules.USUAL_DAYS, daily_range_forecast_2.DECIMALS) == (364, 4)


def test_it_is_scored_on_the_days_of_the_first_rule():
    assert (FIRST_DAY, SCORED_FROM) == (
        daily_range_forecast.FIRST_DAY, daily_range_forecast.SCORED_FROM)


@pytest.mark.parametrize("times, weekday, weekend", [(1.3, 77, 45), (1.0, 60, 27), (0.7692, 40, 14)])
def test_the_chances_are_the_ones_in_the_accepted_table(times, weekday, weekend):
    """All of the last 28 days that many times the usual distance."""
    distance = lambda back: USUAL * times if 1 <= back <= 28 else USUAL
    assert date.fromisoformat("2027-01-04").weekday() == 0
    for day, percent in (("2027-01-04", weekday), ("2027-01-09", weekend), ("2027-01-10", weekend)):
        # The table is in whole percent, and the file in hundredths of one.
        assert chance(day, distance) == pytest.approx(percent / 100, abs=0.00505)


@pytest.mark.parametrize("wild, weight", [
    (1, 0.49 + 1.89 / 7 + 0.69 / 28), (2, 1.89 / 7 + 0.69 / 28), (7, 1.89 / 7 + 0.69 / 28),
    (8, 0.69 / 28), (28, 0.69 / 28), (29, 0), (0, 0),
])
def test_one_wild_day_counts_in_every_length_it_is_in(wild, weight):
    """And neither the day itself nor the one before the 28 counts at all."""
    found = chance("2027-01-04", lambda back: USUAL * 2 if back == wild else USUAL)
    z = 0.40 + weight * math.log(2)
    assert found == round(1 / (1 + math.exp(-z)), 4)


def test_a_day_without_any_movement_stops_it():
    with pytest.raises(ValueError, match="the same highest and lowest price"):
        chance("2027-01-04", lambda back: 0.0 if back == 28 else USUAL)
    assert chance("2027-01-04", lambda back: 0.0 if back == 29 else USUAL) == 0.5987


def test_a_written_chance_stays_when_the_prices_change(tmp_path, write_json):
    path = tmp_path / "second.json"

    def publish(last, distance):
        records = candles(last, distance)
        return daily_range_forecast_2.publish(path, write_json("price.json", json.dumps(records)))

    first = publish(FIRST_DAY, lambda back: USUAL)
    assert first == {FIRST_DAY: Forecast(0.5987, None)}
    tomorrow = day_after(FIRST_DAY, 1)
    again = publish(tomorrow, lambda back: USUAL * 2 if 1 <= back <= 28 else USUAL)
    assert again[FIRST_DAY] == Forecast(0.5987, True)
    assert again[tomorrow].chance > 0.9
    assert daily_range_forecast_2.load_forecasts(path) == again


@pytest.mark.parametrize("wrong", [1.2, -0.1, 0.43215])
def test_a_chance_the_rule_cannot_write_is_refused(write_json, wrong):
    path = write_json("second.json", json.dumps(
        [{"date": FIRST_DAY, "chance": wrong, "further": None}]))
    with pytest.raises(ValueError, match="a chance the rule never gives"):
        daily_range_forecast_2.load_forecasts(path)


def test_a_missing_file_is_reported_by_its_own_name(tmp_path):
    with pytest.raises(FileNotFoundError, match="Second daily range forecast file"):
        daily_range_forecast_2.load_forecasts(tmp_path / "absent.json")


def test_the_published_forecasts_are_what_the_rule_gives_on_the_published_prices():
    """Compared up to where the shorter of the two ends: a merge can bring one newer."""
    published = daily_range_forecast_2.load_forecasts()
    again = extended({}, daily_price.load_records())
    both = [day for day in published if day in again]
    assert both
    for day in both:
        assert published[day].chance == again[day].chance, day
        if published[day].further is not None and again[day].further is not None:
            assert published[day].further == again[day].further, day
