"""The catalogue stated as a page, which is a file and not a program.

Two kinds of test, as for the catalogue itself. The first writes a page from a
catalogue built out of fixtures and checks what it says and what it refuses to
say. The second takes the page as committed and regenerates it, because a
committed document is only as good as the test that fails when it stops
matching its source.
"""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from datagen import catalog_page, daily_fees, daily_tx_size
from datagen import catalog
from datagen.coins_database import DayCoins
from datagen.daily_addresses import DayAddresses
from datagen.daily_range_forecast import Forecast

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASETS = REPO_ROOT / "datasets"
VIEWER = REPO_ROOT / "viewer"


@pytest.fixture
def sample():
    """Small datasets, enough to be described and then stated."""
    days = [f"2024-04-{day:02d}" for day in range(1, 31)]
    totals = {day: 1000.0 for day in days}
    buckets = {day: [1] * len(daily_tx_size.BUCKET_LABELS) for day in days}
    records = [
        {"timestamp": day, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5,
         "volume": 3.0}
        for day in days
    ]
    return catalog.build(
        totals=totals, buckets=buckets, records=records,
        fees={day: daily_fees.DayFees(2.0, 1.5) for day in days},
        coins={day: DayCoins(5, 3) for day in days},
        forecasts={"2026-12-30": Forecast(0.41, None)},
        second_forecasts={"2026-12-30": Forecast(0.4321, None)},
        addresses={
            day: DayAddresses([1] + [0] * 7, [0.00000001] + [0.0] * 7) for day in days
        },
        written=datetime(2024, 5, 1, 12, 0, 0, tzinfo=timezone.utc),
    )


@pytest.fixture
def page(sample):
    return catalog_page.render(sample)


def panel_of(page: str, anchor: str) -> str:
    """One dataset's section of the page, so a claim about it names it."""
    sections = page.split('<div class="panel dataset"')
    found = [one for one in sections if one.startswith(f' id="{anchor}"')]
    assert len(found) == 1, f"{anchor}: {len(found)} sections on the page"
    return found[0]


# --- what the page says -----------------------------------------------------


def test_a_dataset_is_addressed_by_the_name_it_already_has():
    assert catalog_page.anchor_for("daily_price.json") == "daily_price"
    assert catalog_page.anchor_for("daily_amounts.json") == "daily_amounts"


def test_every_dataset_is_stated_and_addressable(sample, page):
    for entry in sample["datasets"]:
        assert f'id="{catalog_page.anchor_for(entry["file"])}"' in page
        assert entry["title"] in page
        assert entry["meaning"] in page
        assert entry["urls"]["live"] in page
        assert entry["urls"]["pinned"] in page
        for field in entry["fields"]:
            assert field["what"] in page
        for said in entry["surprises"]:
            assert said in page


def test_the_sentences_about_the_data_are_the_catalogue_s(sample, page):
    assert sample["about"] in page
    assert sample["notable_days_how_chosen"] in page


def test_no_count_is_typed(sample):
    """A figure on the page comes from the catalogue, so it moves when it does."""
    moved = copy.deepcopy(sample)
    moved["datasets"][0]["coverage"] = {
        "first_day": "2009-01-03", "last_day": "2031-01-01", "days": 12345,
    }
    anchor = catalog_page.anchor_for(moved["datasets"][0]["file"])
    section = panel_of(catalog_page.render(moved), anchor)
    assert "12,345 days, 2009-01-03 to 2031-01-01" in section
    # And the count it used to carry is gone rather than left beside the new one.
    was = sample["datasets"][0]["coverage"]["days"]
    assert f"{was:,} days" not in section


def test_a_dataset_with_no_days_says_so_rather_than_nothing(sample):
    empty = copy.deepcopy(sample)
    empty["datasets"][0]["coverage"] = {"first_day": None, "last_day": None, "days": 0}
    anchor = catalog_page.anchor_for(empty["datasets"][0]["file"])
    section = panel_of(catalog_page.render(empty), anchor)
    assert "no days yet" in section
    assert "None" not in section


def test_a_dataset_that_names_no_tool_is_not_given_empty_brackets(sample):
    quiet = copy.deepcopy(sample)
    quiet["datasets"][0]["verification"] = {"compares": "nothing yet", "tool": None}
    anchor = catalog_page.anchor_for(quiet["datasets"][0]["file"])
    section = panel_of(catalog_page.render(quiet), anchor)
    assert "nothing yet" in section
    assert "nothing yet ()" not in section


def test_a_dataset_that_is_not_ours_to_license_keeps_its_own_terms(sample, page):
    price = [one for one in sample["datasets"] if one["file"] == "daily_price.json"][0]
    assert price["license_note"] in page
    # The wording is the project's one wording, so it is checked as written
    # rather than as "something about Binance".
    assert catalog.PRICE_TERMS in page


# The catalogue is prose written by people, and the page is a file served to
# everybody. An apostrophe in a note is ordinary; a `<` in one is not, and the
# day it happens the page must still be a page.
def test_prose_from_the_catalogue_cannot_write_markup(sample):
    dangerous = copy.deepcopy(sample)
    dangerous["datasets"][0]["meaning"] = "a < b & c > d <script>alert(1)</script>"
    anchor = catalog_page.anchor_for(dangerous["datasets"][0]["file"])
    section = panel_of(catalog_page.render(dangerous), anchor)
    assert "<script>alert(1)</script>" not in section
    assert "a &lt; b &amp; c &gt; d" in section
    # An apostrophe is left alone: the page is read by people checking it
    # against the catalogue, and &#x27; in every other word is unreadable.
    assert "day's" in catalog_page.render(sample)


# --- the header, which is not this module's to write ------------------------


def test_the_header_is_taken_from_the_site_and_marks_this_page(page):
    assert '<a href="catalog.html" aria-current="page">Data</a>' in page
    assert '<a href="index.html">Dashboard</a>' in page
    assert page.count('aria-current="page"') == 1


def test_a_header_that_cannot_be_taken_is_not_invented(tmp_path, sample):
    bare = tmp_path / "no-header.html"
    bare.write_text("<html><body>nothing here</body></html>", encoding="utf-8")
    with pytest.raises(ValueError, match="no site header"):
        catalog_page.render(sample, source=bare)

    nameless = tmp_path / "no-entry.html"
    nameless.write_text(
        '<header class="site"><nav><a href="index.html">Dashboard</a></nav></header>',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="no entry for catalog.html"):
        catalog_page.render(sample, source=nameless)


# --- the file that is committed ---------------------------------------------


def test_the_page_is_written_where_it_is_read(tmp_path, sample):
    target = tmp_path / "catalog.html"
    written = catalog_page.publish(target, catalogue=sample)
    assert target.read_text(encoding="utf-8") == written
    assert written.startswith("<!doctype html>")
    assert written.endswith("</html>\n")


def test_the_committed_page_is_what_the_committed_catalogue_states():
    """The one test that holds the document to its source.

    It fails on the day somebody edits the page by hand, and on the day the
    catalogue moves and the page does not -- which, since the catalogue moves
    hourly, is the failure this page exists to prevent.
    """
    catalogue = json.loads((DATASETS / "catalog.json").read_text(encoding="utf-8"))
    expected = catalog_page.render(catalogue)
    committed = (VIEWER / "catalog.html").read_text(encoding="utf-8")
    assert committed == expected, (
        "viewer/catalog.html is not what datasets/catalog.json states. "
        "Run: python -m datagen.catalog_page"
    )
