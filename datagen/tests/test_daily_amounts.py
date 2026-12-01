"""Tests for the published daily on-chain amounts reader.

No node, no databases, no network: every test builds its own JSON file.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from datagen import daily_amounts

VALID = {
    "2009-01-09": 350.0,
    "2009-01-03": 50.0,
    "2026-11-29": 363123.61302884,
}


@pytest.fixture
def amounts_file(write_json):
    def _write(payload: object) -> Path:
        return write_json("daily_amounts.json", json.dumps(payload))

    return _write


# --- the happy path ---------------------------------------------------------


def test_totals_are_ordered_by_day(amounts_file):
    totals = daily_amounts.load_totals(amounts_file(VALID))

    assert list(totals) == ["2009-01-03", "2009-01-09", "2026-11-29"]
    assert totals["2009-01-03"] == pytest.approx(50.0)


def test_a_gap_in_the_days_is_allowed(amounts_file):
    """The chain had no blocks between 2009-01-03 and 2009-01-09."""
    totals = daily_amounts.load_totals(amounts_file(VALID))

    assert "2009-01-04" not in totals
    assert len(totals) == 3


def test_zero_total_is_allowed(amounts_file):
    totals = daily_amounts.load_totals(amounts_file({"2020-01-01": 0}))

    assert totals["2020-01-01"] == 0.0


def test_integer_total_becomes_float(amounts_file):
    totals = daily_amounts.load_totals(amounts_file({"2020-01-01": 50}))

    assert isinstance(totals["2020-01-01"], float)


def test_series_is_sorted_and_named(amounts_file):
    series = daily_amounts.load(amounts_file(VALID))

    assert series.name == "amount"
    assert series.index.name == "date"
    assert list(series.index.strftime("%Y-%m-%d")) == [
        "2009-01-03", "2009-01-09", "2026-11-29",
    ]
    assert series.iloc[0] == pytest.approx(50.0)
    assert str(series.dtype) == "float64"


def test_days_accessor(amounts_file):
    assert daily_amounts.load_days(amounts_file(VALID)) == [
        "2009-01-03", "2009-01-09", "2026-11-29",
    ]


# --- the file itself --------------------------------------------------------


def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="Daily amounts file not found"):
        daily_amounts.load_totals(tmp_path / "absent.json")


def test_malformed_json_reports_the_position(write_json):
    path = write_json("daily_amounts.json", '{"2020-01-01": 50,}')

    with pytest.raises(ValueError, match=r"Invalid JSON in .*line 1, column"):
        daily_amounts.load_totals(path)


# --- payload shape ----------------------------------------------------------


def test_array_payload_is_rejected(amounts_file):
    with pytest.raises(ValueError, match="must be a JSON object mapping day to total, got list"):
        daily_amounts.load_totals(amounts_file([["2020-01-01", 50.0]]))


def test_empty_payload_is_rejected(amounts_file):
    with pytest.raises(ValueError, match="is empty"):
        daily_amounts.load_totals(amounts_file({}))


def test_duplicate_day_is_rejected(write_json):
    """json.loads keeps the last value for a repeated key, losing the other."""
    path = write_json(
        "daily_amounts.json",
        '{"2020-01-01": 50.0, "2020-01-02": 60.0, "2020-01-01": 999.0}',
    )

    with pytest.raises(ValueError, match="Duplicate key '2020-01-01'"):
        daily_amounts.load_totals(path)


# --- days -------------------------------------------------------------------


@pytest.mark.parametrize("day", ["01-01-2020", "2020/01/01", "2020-1-1", "20200101", ""])
def test_badly_formatted_day_is_rejected(amounts_file, day):
    with pytest.raises(ValueError, match="Key 0 must"):
        daily_amounts.load_totals(amounts_file({day: 50.0}))


def test_impossible_date_is_rejected(amounts_file):
    with pytest.raises(ValueError, match=r"Key 0 must match %Y-%m-%d"):
        daily_amounts.load_totals(amounts_file({"2020-02-30": 50.0}))


def test_the_offending_key_is_located_by_position(amounts_file):
    with pytest.raises(ValueError, match="Key 2 must"):
        daily_amounts.load_totals(
            amounts_file({"2020-01-01": 1.0, "2020-01-02": 2.0, "nope": 3.0})
        )


# --- totals -----------------------------------------------------------------


def test_negative_total_is_rejected(amounts_file):
    with pytest.raises(ValueError, match="Day '2020-01-01' total must be greater than or equal to 0"):
        daily_amounts.load_totals(amounts_file({"2020-01-01": -1.0}))


@pytest.mark.parametrize("value", ["50.0", None, [50.0], {"btc": 50.0}, True])
def test_non_numeric_total_is_rejected(amounts_file, value):
    with pytest.raises(ValueError, match="must be a finite non-negative number"):
        daily_amounts.load_totals(amounts_file({"2020-01-01": value}))


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_total_is_rejected(write_json, literal):
    """The old reader dropped these days silently instead of raising."""
    path = write_json("daily_amounts.json", f'{{"2020-01-01": {literal}}}')

    with pytest.raises(ValueError, match="Day '2020-01-01' total must be"):
        daily_amounts.load_totals(path)


def test_a_bad_value_raises_instead_of_dropping_the_day(write_json):
    """The guarantee that matters most: a bad value is reported, not skipped.

    Skipping the value instead would hand back this payload as two usable days,
    with nothing anywhere reporting that the middle one was lost.
    """
    path = write_json(
        "daily_amounts.json",
        '{"2020-01-01": 50.0, "2020-01-02": "oops", "2020-01-03": 70.0}',
    )

    with pytest.raises(ValueError):
        daily_amounts.load_totals(path)


# --- the published dataset --------------------------------------------------


def test_the_real_dataset_passes_validation():
    from datagen.paths import DAILY_AMOUNTS_JSON

    if not DAILY_AMOUNTS_JSON.is_file():
        pytest.skip(f"{DAILY_AMOUNTS_JSON} is not present")

    totals = daily_amounts.load_totals(DAILY_AMOUNTS_JSON)

    assert len(totals) > 6000, "the dataset starts in 2009; it should not be short"
    assert list(totals) == sorted(totals)
    assert min(totals.values()) > 0
    assert list(totals)[0] == "2009-01-03", "the dataset starts at the genesis day"
