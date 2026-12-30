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

import math
import statistics
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from datagen import daily_price
from datagen.paths import DAILY_RANGE_FORECAST_JSON
from datagen.validation import as_finite_number, read_json_file, validate_day, write_json_file

DEFAULT_PATH = str(DAILY_RANGE_FORECAST_JSON)
FIELDS = ("date", "chance", "further")

#: The first day with a chance. The days before `SCORED_FROM` are published and
#: not scored, because the first of them had begun when the rule was.
FIRST_DAY = "2026-12-30"
SCORED_FROM = "2027-01-04"

USUAL_DAYS = 364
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


class Forecast(NamedTuple):
    """The chance given to one day, and what the day then did."""

    chance: float
    further: bool | None


def load_forecasts(path: str | Path = DEFAULT_PATH) -> dict[str, Forecast]:
    """Read and validate the dataset, by day and in day order.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload is not what this module writes.
    """
    payload = read_json_file(path, what="Daily range forecast file")
    return _validated(payload, source=path)


def publish(
    path: str | Path = DEFAULT_PATH,
    prices_path: str | Path = daily_price.DEFAULT_PATH,
) -> dict[str, Forecast]:
    """Add a chance for each new day, and what the finished days did.

    A day that is already in the file keeps its chance, and once it is over it
    keeps what it did. Days missed because nothing ran are added with the chance
    the rule would have given, since the rule leaves nothing to decide.

    A file that cannot be read stops the run instead of being written again: the
    chances in it cannot be made a second time on the day they were for.
    """
    known = load_forecasts(path) if Path(path).is_file() else {}
    forecasts = extended(known, daily_price.load_records(prices_path))
    payload = [{"date": day, **forecast._asdict()} for day, forecast in forecasts.items()]
    _validated(payload, source="the updated forecasts")
    write_json_file(path, payload)
    return forecasts


def extended(
    known: dict[str, Forecast], records: Sequence[dict[str, Any]],
) -> dict[str, Forecast]:
    """The forecasts for every day from the first one to the newest candle.

    The newest candle is a day still in progress. It gets a chance, which needs
    only the days before it, and its own distance is not looked at.
    """
    distances = {
        record["timestamp"]: math.log(record["high"] / record["low"]) for record in records
    }
    newest = max(distances)
    forecasts = dict(known)
    # One that is known and settled is not worked out again, not even to compare.
    day = min((day for day, one in known.items() if one.further is None), default=None)
    if day is None:
        day = _next_day(max(known)) if known else FIRST_DAY
    while day <= newest:
        before = _distances_before(day, distances)
        usual = statistics.median(before)
        if day not in forecasts:
            wild = statistics.median(before[-RECENT_DAYS:]) > usual
            weekend = date.fromisoformat(day).weekday() >= 5
            forecasts[day] = Forecast(CHANCES[Kind(weekend, wild)], None)
        if day < newest:
            forecasts[day] = forecasts[day]._replace(further=distances[day] > usual)
        day = _next_day(day)
    return forecasts


def _distances_before(day: str, distances: dict[str, float]) -> list[float]:
    """How far each of the 364 days before `day` travelled, the oldest first."""
    end = date.fromisoformat(day)
    days = [(end - timedelta(days=back)).isoformat() for back in range(USUAL_DAYS, 0, -1)]
    missing = [one for one in days if one not in distances]
    if missing:
        raise ValueError(
            f"The chance for {day} needs the {USUAL_DAYS} days before it, and the prices "
            f"have no candle for {len(missing)} of them, the first on {missing[0]}."
        )
    return [distances[one] for one in days]


def _next_day(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def _validated(payload: Any, *, source: object) -> dict[str, Forecast]:
    if not isinstance(payload, list):
        raise ValueError(
            f"The forecasts in {source} must be a JSON array, got {type(payload).__name__}."
        )
    if not payload:
        raise ValueError(f"The forecasts in {source} are empty.")

    forecasts: dict[str, Forecast] = {}
    expected = FIRST_DAY
    for index, row in enumerate(payload):
        where = f"Entry {index}"
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError(f"{where} must have exactly the fields {', '.join(FIELDS)}.")
        day = validate_day(row["date"], where=where, field="date")
        if day != expected:
            raise ValueError(f"{where} must be the day {expected}, got {day}.")
        chance = as_finite_number(
            row["chance"], where=f"{where} field 'chance'", requirement="a chance"
        )
        if chance not in CHANCES.values():
            raise ValueError(f"{where} has a chance the rule never gives: {chance!r}.")
        further = row["further"]
        if not isinstance(further, bool) and further is not None:
            raise ValueError(f"{where} field 'further' must be true, false or null, got {further!r}.")
        if further is None and index != len(payload) - 1:
            raise ValueError(f"{where} is a day that is over and does not say what it did.")
        forecasts[day] = Forecast(chance, further)
        expected = _next_day(day)
    return forecasts
