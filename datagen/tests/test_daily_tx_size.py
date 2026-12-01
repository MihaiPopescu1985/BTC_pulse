"""Tests for the published daily transaction-size composition reader.

No node, no databases, no network: every test builds its own JSON file.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from datagen import daily_tx_size
from datagen.daily_tx_size import BUCKET_LABELS, HEADER

ROW_A = ["2009-01-03", 0, 0, 0, 0, 0, 0, 0, 1]
ROW_B = ["2009-01-09", 1, 2, 3, 4, 5, 6, 7, 8]
VALID = [list(HEADER), ROW_A, ROW_B]


def _row(day: str = "2020-01-01", **counts: int) -> list:
    row = [day] + [0] * len(BUCKET_LABELS)
    for label, value in counts.items():
        row[1 + int(label.removeprefix("b"))] = value
    return row


@pytest.fixture
def tx_size_file(write_json):
    def _write(payload: object) -> Path:
        return write_json("daily_tx_size.json", json.dumps(payload))

    return _write


# --- the happy path ---------------------------------------------------------


def test_buckets_are_keyed_by_day(tx_size_file):
    buckets = daily_tx_size.load_buckets(tx_size_file(VALID))

    assert list(buckets) == ["2009-01-03", "2009-01-09"]
    assert buckets["2009-01-03"] == [0, 0, 0, 0, 0, 0, 0, 1]
    assert buckets["2009-01-09"] == [1, 2, 3, 4, 5, 6, 7, 8]


def test_a_gap_in_the_days_is_allowed(tx_size_file):
    buckets = daily_tx_size.load_buckets(tx_size_file(VALID))

    assert "2009-01-04" not in buckets


def test_frame_has_one_integer_column_per_bucket(tx_size_file):
    frame = daily_tx_size.load(tx_size_file(VALID))

    assert list(frame.columns) == list(BUCKET_LABELS)
    assert frame.index.name == "date"
    assert list(frame.index.strftime("%Y-%m-%d")) == ["2009-01-03", "2009-01-09"]
    assert all(str(dtype) == "int64" for dtype in frame.dtypes)
    assert frame.loc["2009-01-09", "1000+ BTC"] == 8


def test_days_accessor(tx_size_file):
    assert daily_tx_size.load_days(tx_size_file(VALID)) == ["2009-01-03", "2009-01-09"]


def test_the_header_is_the_published_contract():
    assert HEADER[0] == "date"
    assert len(BUCKET_LABELS) == 8
    assert BUCKET_LABELS[0] == "0-0.001 BTC"
    assert BUCKET_LABELS[-1] == "1000+ BTC"


# --- the file itself --------------------------------------------------------


def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="Daily transaction size file not found"):
        daily_tx_size.load_buckets(tmp_path / "absent.json")


def test_malformed_json_reports_the_position(write_json):
    path = write_json("daily_tx_size.json", '[["date",]]')

    with pytest.raises(ValueError, match=r"Invalid JSON in .*line 1, column"):
        daily_tx_size.load_buckets(path)


# --- payload shape ----------------------------------------------------------


def test_object_payload_is_rejected(tx_size_file):
    with pytest.raises(ValueError, match="must be a JSON array of rows, got dict"):
        daily_tx_size.load_buckets(tx_size_file({"2020-01-01": [1]}))


def test_empty_payload_is_rejected(tx_size_file):
    with pytest.raises(ValueError, match="is empty"):
        daily_tx_size.load_buckets(tx_size_file([]))


def test_header_only_payload_is_rejected(tx_size_file):
    """What a truncated export looks like at its smallest."""
    with pytest.raises(ValueError, match="has a header but no rows"):
        daily_tx_size.load_buckets(tx_size_file([list(HEADER)]))


def test_missing_header_is_rejected(tx_size_file):
    with pytest.raises(ValueError, match="must start with the header"):
        daily_tx_size.load_buckets(tx_size_file([ROW_A, ROW_B]))


def test_renamed_bucket_in_the_header_is_rejected(tx_size_file):
    """A changed bucket scheme must be noticed, not silently reinterpreted."""
    header = list(HEADER)
    header[1] = "0-0.002 BTC"

    with pytest.raises(ValueError, match="must start with the header"):
        daily_tx_size.load_buckets(tx_size_file([header, ROW_A]))


def test_reordered_buckets_in_the_header_are_rejected(tx_size_file):
    header = [HEADER[0], *reversed(BUCKET_LABELS)]

    with pytest.raises(ValueError, match="must start with the header"):
        daily_tx_size.load_buckets(tx_size_file([header, ROW_A]))


# --- rows -------------------------------------------------------------------


def test_non_array_row_is_rejected(tx_size_file):
    with pytest.raises(ValueError, match="Row 1 must be a JSON array, got dict"):
        daily_tx_size.load_buckets(tx_size_file([list(HEADER), {"date": "2020-01-01"}]))


@pytest.mark.parametrize("width", [2, 8, 10])
def test_wrong_row_width_is_rejected(tx_size_file, width):
    row = ["2020-01-01"] + [0] * (width - 1)

    with pytest.raises(ValueError, match=f"Row 1 must hold 9 values .*got {width}"):
        daily_tx_size.load_buckets(tx_size_file([list(HEADER), row]))


@pytest.mark.parametrize("day", ["01-01-2020", "2020/01/01", "2020-1-1", ""])
def test_badly_formatted_day_is_rejected(tx_size_file, day):
    with pytest.raises(ValueError, match="Row 1 field 'date' must"):
        daily_tx_size.load_buckets(tx_size_file([list(HEADER), _row(day)]))


def test_duplicate_day_is_rejected(tx_size_file):
    with pytest.raises(ValueError, match="Duplicate day '2020-01-01' found at row 2"):
        daily_tx_size.load_buckets(
            tx_size_file([list(HEADER), _row("2020-01-01"), _row("2020-01-01")])
        )


def test_descending_days_are_rejected(tx_size_file):
    with pytest.raises(ValueError, match="does not come after the previous row's"):
        daily_tx_size.load_buckets(
            tx_size_file([list(HEADER), _row("2020-01-02"), _row("2020-01-01")])
        )


def test_the_offending_row_is_located_by_index(tx_size_file):
    with pytest.raises(ValueError, match="Row 3 field 'date' must"):
        daily_tx_size.load_buckets(
            tx_size_file([list(HEADER), _row("2020-01-01"), _row("2020-01-02"), _row("nope")])
        )


# --- counts -----------------------------------------------------------------


def test_negative_count_is_rejected(tx_size_file):
    row = _row("2020-01-01", b0=-1)

    with pytest.raises(ValueError, match="Row 1 bucket '0-0.001 BTC' must be greater than or equal to 0"):
        daily_tx_size.load_buckets(tx_size_file([list(HEADER), row]))


@pytest.mark.parametrize("value", ["5", None, [5], 5.5, True])
def test_non_integer_count_is_rejected(tx_size_file, value):
    row = _row("2020-01-01")
    row[3] = value

    with pytest.raises(ValueError, match="bucket '0.01-0.1 BTC' must be a non-negative whole number"):
        daily_tx_size.load_buckets(tx_size_file([list(HEADER), row]))


def test_integral_float_count_is_rejected(tx_size_file):
    """3.0 means the exporter changed shape; round it away and nobody notices."""
    row = _row("2020-01-01")
    row[1] = 3.0

    with pytest.raises(ValueError, match="must be a non-negative whole number, got 3.0"):
        daily_tx_size.load_buckets(tx_size_file([list(HEADER), row]))


@pytest.mark.parametrize("literal", ["NaN", "Infinity"])
def test_non_finite_count_is_rejected(write_json, literal):
    header = json.dumps(list(HEADER))
    path = write_json(
        "daily_tx_size.json",
        f'[{header}, ["2020-01-01", {literal}, 0, 0, 0, 0, 0, 0, 0]]',
    )

    with pytest.raises(ValueError, match="must be a non-negative whole number"):
        daily_tx_size.load_buckets(path)


def test_a_bad_row_raises_instead_of_dropping_the_day(write_json):
    """The guarantee that matters most: a bad row is reported, not skipped.

    Skipping the row instead would hand back this payload as two usable days,
    with nothing anywhere reporting that the middle one was lost.
    """
    header = json.dumps(list(HEADER))
    path = write_json(
        "daily_tx_size.json",
        f'[{header}, ["2020-01-01", 1, 0, 0, 0, 0, 0, 0, 0],'
        f' ["2020-01-02", "x", 0, 0, 0, 0, 0, 0, 0],'
        f' ["2020-01-03", 2, 0, 0, 0, 0, 0, 0, 0]]',
    )

    with pytest.raises(ValueError):
        daily_tx_size.load_buckets(path)


# --- the published dataset --------------------------------------------------


def test_the_real_dataset_passes_validation():
    from datagen.paths import DAILY_TX_SIZE_JSON

    if not DAILY_TX_SIZE_JSON.is_file():
        pytest.skip(f"{DAILY_TX_SIZE_JSON} is not present")

    buckets = daily_tx_size.load_buckets(DAILY_TX_SIZE_JSON)

    assert len(buckets) > 6000, "the dataset starts in 2009; it should not be short"
    assert list(buckets) == sorted(buckets)
    assert list(buckets)[0] == "2009-01-03", "the dataset starts at the genesis day"
    assert all(len(counts) == len(BUCKET_LABELS) for counts in buckets.values())


def test_the_two_onchain_datasets_cover_the_same_days():
    """A real invariant, and the one a truncated export breaks.

    Both datasets are built from the same main chain, so they hold exactly the
    same days -- including the same five-day hole in January 2009. Neither
    reader can see this on its own, which is why it is checked here.
    """
    from datagen import daily_amounts
    from datagen.paths import DAILY_AMOUNTS_JSON, DAILY_TX_SIZE_JSON

    if not (DAILY_AMOUNTS_JSON.is_file() and DAILY_TX_SIZE_JSON.is_file()):
        pytest.skip("the published datasets are not both present")

    amount_days = set(daily_amounts.load_days(DAILY_AMOUNTS_JSON))
    size_days = set(daily_tx_size.load_days(DAILY_TX_SIZE_JSON))

    assert amount_days == size_days, (
        f"only in amounts: {sorted(amount_days - size_days)[:10]}; "
        f"only in tx_size: {sorted(size_days - amount_days)[:10]}"
    )
