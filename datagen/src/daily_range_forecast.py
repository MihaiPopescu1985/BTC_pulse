"""Publish a fixed rule's chance that a day's price travels further than usual.

How far a day travels is ``ln(high / low)``, and the usual distance is the median
of the 364 days before it. When a day ends, the rule asks whether the median of
the last 14 days is above the usual one, and whether the next day is a weekend.
Each of the four answers has a chance of its own.

**Nothing in the rule may change**, neither the lengths nor the four chances. It is
scored on days that had not begun when it was published, and a rule adjusted along
the way is scored on nothing. A better idea is another dataset with a score of its
own. ``ROADMAP.md`` holds the rule, its rivals and the two dates that decide, as
they were written down before this module.

The published file is a JSON array of objects:

    {
        "date": "2026-12-30",
        "chance": 0.75,
        "further": true
    }

``further`` says whether the day did travel further than usual, and is null until
the day is over. **A chance that is written is never written again**, whatever
happens to the prices it came from, so the history of the file shows when each was
made.
"""
from __future__ import annotations

import statistics
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

from datagen import daily_price, fixed_rules
from datagen.fixed_rules import USUAL_DAYS, Forecast
from datagen.paths import DAILY_RANGE_FORECAST_JSON

DEFAULT_PATH = str(DAILY_RANGE_FORECAST_JSON)

#: The first day with a chance. The days before `SCORED_FROM` are published and
#: not scored, because the first of them had begun when the rule was.
FIRST_DAY = "2026-12-30"
SCORED_FROM = "2027-01-04"

RECENT_DAYS = 14


class Kind(NamedTuple):
    """What the rule knows of a day before it begins."""

    weekend: bool
    after_wild_weeks: bool


#: How often each kind of day travelled further than usual, on the 3,058 days from
#: 2018-08-16 to 2026-12-29.
CHANCES = {
    Kind(weekend=False, after_wild_weeks=True): 0.75,
    Kind(weekend=False, after_wild_weeks=False): 0.41,
    Kind(weekend=True, after_wild_weeks=True): 0.45,
    Kind(weekend=True, after_wild_weeks=False): 0.14,
}


def _chance(day: str, before: list[float]) -> float:
    wild = statistics.median(before[-RECENT_DAYS:]) > statistics.median(before)
    return CHANCES[Kind(fixed_rules.is_weekend(day), wild)]


RULE = fixed_rules.FixedRule(
    what="Daily range forecast file", first_day=FIRST_DAY, chance=_chance,
    gives=lambda chance: chance in CHANCES.values(),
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
