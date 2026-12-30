"""The catalogue said in schema.org, which is the catalogue said twice.

What makes that safe is that the second saying is generated from the first, so
these tests are mostly about one thing: that no block claims something the
catalogue beside it does not. The licence is where that matters most -- the
price series is the one file here nobody may relicense, and a `license`
property on it would be this project granting rights it does not hold, stated
in the one vocabulary a machine will act on without reading the page.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from datagen import catalog, catalog_page, daily_fees, daily_tx_size, structured_data
from datagen.coins_database import DayCoins

REPO_ROOT = Path(__file__).resolve().parents[2]
VIEWER = REPO_ROOT / "viewer"

PAGE_URL = "https://example.invalid/viewer/catalog.html"


@pytest.fixture
def sample():
    """Small datasets, enough to be described."""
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
        written=datetime(2024, 5, 1, 12, 0, 0, tzinfo=timezone.utc),
    )


@pytest.fixture
def blocks(sample):
    """One node per dataset, keyed by the panel it belongs to."""
    return {
        catalog_page.anchor_for(entry["file"]): structured_data.dataset_node(
            entry,
            page_url=PAGE_URL,
            anchor=catalog_page.anchor_for(entry["file"]),
            archive=sample["archive"],
        )
        for entry in sample["datasets"]
    }


def committed_blocks() -> list[dict]:
    """What the page as committed says to a machine."""
    html = (VIEWER / "catalog.html").read_text(encoding="utf-8")
    found = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL,
    )
    return [json.loads(payload) for payload in found]


def test_every_dataset_carries_what_is_required(blocks):
    """`name` and `description` are the two an engine will not do without."""
    assert blocks
    for anchor, node in blocks.items():
        assert node["@type"] == "Dataset", anchor
        assert node["name"].startswith(structured_data.NAME_PREFIX), anchor
        # The range a description is read within: shorter is treated as no
        # description, and only the first 5,000 characters are indexed.
        assert 50 <= len(node["description"]) <= 5000, (anchor, len(node["description"]))


def test_the_price_grants_nothing_and_says_so(blocks):
    """The one claim this markup must never make."""
    price = blocks["daily_price"]
    assert "license" not in price, (
        "the price series carries a licence, which this project may not grant"
    )
    assert catalog.PRICE_TERMS in price["description"], (
        "with no licence property, the terms have nowhere else to be said"
    )
    assert price["creator"]["name"] == "Binance"


def test_the_forecasts_are_made_here_and_grant_nothing_either(blocks):
    """Made by this project, out of prices it may not license."""
    for name in ("daily_range_forecast", "daily_range_forecast_2"):
        forecast = blocks[name]
        assert "license" not in forecast
        assert catalog.PRICE_TERMS in forecast["description"]
        assert forecast["creator"] == structured_data.CREATOR


def test_what_the_project_licenses_names_one_version(blocks):
    """A licence URL without a version identifies a family, not a licence."""
    for anchor in ("daily_amounts", "daily_tx_size", "daily_fees", "daily_coins", "daily_addresses"):
        licence = blocks[anchor]["license"]
        assert licence == "https://creativecommons.org/publicdomain/zero/1.0/", anchor
        assert blocks[anchor]["creator"] == structured_data.CREATOR, anchor


def test_the_id_distinguishes_them_and_the_url_does_not(blocks):
    """Three datasets, one page: the fragment is what tells them apart.

    `url` is the page describing the dataset, which is the same page for all
    three, so it carries no fragment -- the thing a `rel="canonical"` may never
    carry either.
    """
    ids = [node["@id"] for node in blocks.values()]
    assert len(set(ids)) == len(ids), "two datasets share an identity"
    for anchor, node in blocks.items():
        assert node["@id"] == f"{PAGE_URL}#{anchor}"
        assert node["url"] == PAGE_URL
        assert "#" not in node["url"]


def test_the_coverage_is_the_catalogue_s_and_not_typed(sample, blocks):
    for entry in sample["datasets"]:
        node = blocks[catalog_page.anchor_for(entry["file"])]
        coverage = entry["coverage"]
        assert node["temporalCoverage"] == (
            f"{coverage['first_day']}/{coverage['last_day']}"
        )


def test_a_dataset_with_no_days_states_no_coverage(sample):
    """Found by the page's own test, which had already learned this lesson.

    The prose says "no days yet". The first version of this markup said
    "None/None", which is not a worse sentence but a false one: an engine
    parsing it gets a temporal extent that does not exist.
    """
    entry = dict(sample["datasets"][0])
    entry["coverage"] = {"first_day": None, "last_day": None, "days": 0}
    node = structured_data.dataset_node(entry, page_url=PAGE_URL, anchor="a")
    assert "temporalCoverage" not in node
    assert "None" not in json.dumps(node)


def test_the_download_is_an_address_and_not_a_template(sample, blocks):
    """The pinned URL is a shape with `{commit}` in it, and is left out.

    It is the obvious second distribution to offer and it cannot be offered:
    nothing here knows the commit it is about to be committed in, so any value
    written would be a download link that 404s.
    """
    for entry in sample["datasets"]:
        node = blocks[catalog_page.anchor_for(entry["file"])]
        downloads = node["distribution"]
        assert len(downloads) == 1
        url = downloads[0]["contentUrl"]
        assert url == entry["urls"]["live"]
        assert "{" not in url, url
        assert downloads[0]["encodingFormat"] == "application/json"


def test_every_column_is_stated_with_its_unit(sample, blocks):
    for entry in sample["datasets"]:
        node = blocks[catalog_page.anchor_for(entry["file"])]
        measured = node["variableMeasured"]
        assert [one["name"] for one in measured] == [
            field["name"] for field in entry["fields"]
        ]
        assert all(one["unitText"] for one in measured), entry["file"]


def test_a_description_cannot_end_the_block_it_is_written_into(sample):
    """The injection that costs a page rather than a field.

    Nothing in the catalogue contains `</script>` today. If one ever did, an
    unescaped `<` would be read by the HTML parser before the JSON parser saw
    it: the block would end early and the rest of the catalogue would be
    printed onto the page as text.
    """
    entry = dict(sample["datasets"][0])
    entry["meaning"] = "A day's total. </script><script>alert(1)</script> And more."
    node = structured_data.dataset_node(entry, page_url=PAGE_URL, anchor="a")
    written = structured_data.block(node)

    assert written.count("</script>") == 1, "the block was ended early"
    assert "<script>alert" not in written
    payload = written.split(">", 1)[1].rsplit("<", 1)[0]
    assert "alert(1)" in json.loads(payload)["description"], (
        "escaping changed what the JSON says"
    )


def test_the_committed_page_states_every_dataset_to_a_machine():
    """Read back as a machine reads it, which byte equality does not check.

    The test that regenerates the page compares bytes, so a block that is
    valid markup and invalid JSON would pass it twice over.
    """
    catalogue = catalog.load()
    nodes = committed_blocks()
    assert len(nodes) == len(catalogue["datasets"])
    stated = {node["@id"].rsplit("#", 1)[1] for node in nodes}
    assert stated == {
        catalog_page.anchor_for(entry["file"]) for entry in catalogue["datasets"]
    }
    for node in nodes:
        assert node["@context"] == structured_data.CONTEXT
        assert node["url"] == catalog_page.PAGE_URL
        assert node["distribution"][0]["contentUrl"].startswith(catalog.LIVE_BASE)
        assert node["includedInDataCatalog"]["identifier"] == catalog.ARCHIVE_URL


def test_the_doi_identifies_the_catalogue_and_never_one_dataset(sample, blocks):
    """A DOI on a `Dataset` would claim it identifies that dataset.

    It does not. It identifies a dated snapshot of the whole repository --
    code, articles and every data file, the series this project licenses
    nothing over included. Said of the catalogue the datasets belong to, it is
    true and still leads a reader to the archive that holds them.
    """
    for anchor, node in blocks.items():
        assert node["includedInDataCatalog"]["identifier"] == sample["archive"]
        assert "identifier" not in node, f"{anchor} claims the DOI as its own"


def test_a_copy_elsewhere_is_claimed_only_where_there_is_one(sample, blocks):
    """`sameAs` is read as "the same thing, over there".

    The price series is published nowhere else, because this project may not
    publish it anywhere else, so a block for it carries no such claim -- the
    same fact that keeps it out of the export, in the vocabulary a machine
    acts on.
    """
    for entry in sample["datasets"]:
        node = blocks[catalog_page.anchor_for(entry["file"])]
        mirrors = [mirror["url"] for mirror in entry["mirrors"]]
        if mirrors:
            assert node["sameAs"] == mirrors
        else:
            assert "sameAs" not in node, f"{entry['file']} is published nowhere else"

    price = blocks[catalog_page.anchor_for("daily_price.json")]
    assert "sameAs" not in price


def test_a_dataset_without_the_archive_states_no_identifier(sample):
    """The DOI is passed in, so a page that has none says nothing about one."""
    entry = sample["datasets"][0]
    node = structured_data.dataset_node(
        entry, page_url=PAGE_URL, anchor=catalog_page.anchor_for(entry["file"]),
    )
    assert "identifier" not in node["includedInDataCatalog"]


def test_the_author_is_the_one_the_project_cites():
    """`CITATION.cff` is where this project states who made the data.

    Said in two files because they are read by different things, so a test
    holds them together rather than a convention.
    """
    cff = (REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8")
    family = re.search(r"family-names:\s*(.+)", cff).group(1).strip()
    given = re.search(r"given-names:\s*(.+)", cff).group(1).strip()
    assert structured_data.CREATOR["name"] == f"{given} {family}"
