"""What every published rule about a day's range shares, whatever its chance.

How far a day travels is ``ln(high / low)``, and the usual distance is the median
of the 364 days before it. A rule gives a day the chance of travelling further
than usual, from those 364 days alone, and the day then says whether it did.

A rule is worth something only if its chances were written before the days they
are about, so the promises are kept here, once for all of them: **a chance that is
written is never written again**, every day has one, and a missing candle stops
the run instead of making another rule out of fewer days.

This module knows no rule. Each has a module and a dataset of its own.
"""
from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from datagen import daily_price
from datagen.validation import as_finite_number, read_json_file, validate_day, write_json_file

FIELDS = ("date", "chance", "further")
USUAL_DAYS = 364


class Forecast(NamedTuple):
    """The chance given to one day, and what the day then did."""

    chance: float
    further: bool | None


class FixedRule(NamedTuple):
    """One rule, and the file its chances are kept in."""

    #: What the file is called when it cannot be read.
    what: str
    #: The first day with a chance.
    first_day: str
    #: The chance of a day, from how far each of the 364 days before it travelled.
    chance: Callable[[str, list[float]], float]
    #: Whether the rule can give this chance at all.
    gives: Callable[[float], bool]


def load(rule: FixedRule, path: str | Path) -> dict[str, Forecast]:
    """Read and validate a rule's dataset, by day and in day order.

    Raises:
        FileNotFoundError: the file does not exist.
        ValueError: the payload is not what this module writes.
    """
    return _validated(rule, read_json_file(path, what=rule.what), source=path)


def publish(
    rule: FixedRule, path: str | Path, prices_path: str | Path,
) -> dict[str, Forecast]:
    """Add a chance for each new day, and what the finished days did.

    A day that is already in the file keeps its chance, and once it is over it
    keeps what it did. Days missed because nothing ran are added with the chance
    the rule would have given, since the rule leaves nothing to decide.

    A file that cannot be read stops the run instead of being written again: the
    chances in it cannot be made a second time on the day they were for.
    """
    known = load(rule, path) if Path(path).is_file() else {}
    forecasts = extended(rule, known, daily_price.load_records(prices_path))
    payload = [{"date": day, **forecast._asdict()} for day, forecast in forecasts.items()]
    _validated(rule, payload, source="the updated forecasts")
    write_json_file(path, payload)
    return forecasts


def extended(
    rule: FixedRule, known: dict[str, Forecast], records: Sequence[dict[str, Any]],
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
        day = _next_day(max(known)) if known else rule.first_day
    while day <= newest:
        before = _distances_before(day, distances)
        if day not in forecasts:
            forecasts[day] = Forecast(rule.chance(day, before), None)
        if day < newest:
            usual = statistics.median(before)
            forecasts[day] = forecasts[day]._replace(further=distances[day] > usual)
        day = _next_day(day)
    return forecasts


def is_weekend(day: str) -> bool:
    return date.fromisoformat(day).weekday() >= 5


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


def _validated(rule: FixedRule, payload: Any, *, source: object) -> dict[str, Forecast]:
    if not isinstance(payload, list):
        raise ValueError(
            f"The forecasts in {source} must be a JSON array, got {type(payload).__name__}."
        )
    if not payload:
        raise ValueError(f"The forecasts in {source} are empty.")

    forecasts: dict[str, Forecast] = {}
    expected = rule.first_day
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
        if not rule.gives(chance):
            raise ValueError(f"{where} has a chance the rule never gives: {chance!r}.")
        further = row["further"]
        if not isinstance(further, bool) and further is not None:
            raise ValueError(f"{where} field 'further' must be true, false or null, got {further!r}.")
        if further is None and index != len(payload) - 1:
            raise ValueError(f"{where} is a day that is over and does not say what it did.")
        forecasts[day] = Forecast(chance, further)
        expected = _next_day(day)
    return forecasts
