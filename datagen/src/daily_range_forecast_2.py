"""Publish a second fixed rule's chance that a day's price travels further than usual.

The question is the one of ``daily_range_forecast.py``, and so are the days: how
far a day travels is ``ln(high / low)``, and the usual distance is the median of
the 364 days before it. That rule asks whether the last two weeks were wild or
calm. This one asks how wild, over the last day, the last 7 days and the last 28:
for each it takes the average of ``ln(distance)`` less ``ln(usual distance)``,
weighs the three, and turns the sum into a chance.

**Nothing in the rule may change**, neither the lengths nor the five numbers. It is
scored against the first rule, on days that had not begun when it was published.
``ROADMAP.md`` holds the rule, what was tried before it, and the date that decides,
as they were written down before this module.

The published file is a JSON array of objects:

    {
        "date": "2026-12-30",
        "chance": 0.4321,
        "further": true
    }

``chance`` is written to four decimals, and that is the chance that is scored.
``further`` says whether the day did travel further than usual, and is null until
the day is over. **A chance that is written is never written again**, whatever
happens to the prices it came from, so the history of the file shows when each was
made.
"""
from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from datagen import daily_price, fixed_rules
from datagen.fixed_rules import Forecast
from datagen.paths import DAILY_RANGE_FORECAST_2_JSON

DEFAULT_PATH = str(DAILY_RANGE_FORECAST_2_JSON)

#: The same days as the first rule, so that the two can be read side by side. The
#: days before `SCORED_FROM` are published and not scored.
FIRST_DAY = "2026-12-30"
SCORED_FROM = "2027-01-04"

#: The five numbers, from a fit on the 3,058 days from 2018-08-16 to 2026-12-29.
START = 0.40
WEEKEND = -1.42
#: What the distance over so many last days weighs, against the usual one.
WEIGHTS = {1: 0.49, 7: 1.89, 28: 0.69}

DECIMALS = 4


def _chance(day: str, before: list[float]) -> float:
    if min(before[-max(WEIGHTS):]) <= 0:
        raise ValueError(
            f"The chance for {day} needs days on which the price moved, and one of the "
            f"last {max(WEIGHTS)} has the same highest and lowest price."
        )
    usual = math.log(statistics.median(before))
    total = START + (WEEKEND if fixed_rules.is_weekend(day) else 0.0)
    for days, weight in WEIGHTS.items():
        total += weight * (statistics.fmean(map(math.log, before[-days:])) - usual)
    return round(1 / (1 + math.exp(-total)), DECIMALS)


RULE = fixed_rules.FixedRule(
    what="Second daily range forecast file", first_day=FIRST_DAY, chance=_chance,
    gives=lambda chance: 0 <= chance <= 1 and round(chance, DECIMALS) == chance,
)


def load_forecasts(path: str | Path = DEFAULT_PATH) -> dict[str, Forecast]:
    """Read and validate the dataset, by day and in day order."""
    return fixed_rules.load(RULE, path)


def publish(
    path: str | Path = DEFAULT_PATH,
    prices_path: str | Path = daily_price.DEFAULT_PATH,
) -> dict[str, Forecast]:
    """Add a chance for each new day, and what the finished days did."""
    return fixed_rules.publish(RULE, path, prices_path)


def extended(
    known: dict[str, Forecast], records: Sequence[dict[str, Any]],
) -> dict[str, Forecast]:
    """The forecasts for every day from the first one to the newest candle."""
    return fixed_rules.extended(RULE, known, records)
