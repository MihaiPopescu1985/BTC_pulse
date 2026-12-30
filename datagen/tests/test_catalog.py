"""The catalogue describes the datasets that exist, and keeps describing them.

Two kinds of test here. The first builds a catalogue from fixtures and checks
what it says. The second takes the catalogue and the schemas as published and
checks them against the real datasets, which is the pair that can rot: a
dataset gains a column, or a band is renamed, and the description beside it
goes on saying what used to be true.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import pytest

from datagen import (
    catalog, daily_addresses, daily_fees, daily_range_forecast, daily_range_forecast_2,
    daily_tx_size,
)
from datagen.coins_database import DayCoins

#: Any fixed time. What matters in these tests is never which one, only
#: that it was given rather than read: a catalogue that reads the clock
#: is different bytes every build and cannot be compared with one.
WRITTEN = datetime(2024, 5, 1, 12, 0, 0, tzinfo=timezone.utc)

#: One address with a satoshi, which is a possible end of any day.
ONE_ADDRESS = daily_addresses.DayAddresses([1] + [0] * 7, [0.00000001] + [0.0] * 7)
#: The first day of the forecasts, still in progress.
ONE_FORECAST = {daily_range_forecast.FIRST_DAY: daily_range_forecast.Forecast(0.41, None)}

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASETS = REPO_ROOT / "datasets"


@pytest.fixture
def sample():
    """Small datasets, enough to be described."""
    days = [f"2024-04-{day:02d}" for day in range(1, 29)] + ["2024-04-29", "2024-04-30"]
    totals = {day: 1000.0 for day in days}
    totals["2024-04-29"] = 10.0
    buckets = {day: [1] * len(daily_tx_size.BUCKET_LABELS) for day in days}
    records = [
        {"timestamp": day, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5,
         "volume": 3.0}
        for day in days
    ]
    return catalog.build(
        totals=totals, buckets=buckets, records=records, written=WRITTEN,
        fees={day: daily_fees.DayFees(2.0, 1.5) for day in days},
        coins={day: DayCoins(5, 3) for day in days},
        addresses={day: ONE_ADDRESS for day in days},
        forecasts=ONE_FORECAST,
        second_forecasts=ONE_FORECAST,
    )


def _fixtures():
    days = [f"2024-04-{day:02d}" for day in range(1, 29)]
    return {
        "totals": {day: 1000.0 for day in days},
        "buckets": {day: [1] * len(daily_tx_size.BUCKET_LABELS) for day in days},
        "fees": {day: daily_fees.DayFees(2.0, 1.5) for day in days},
        "coins": {day: DayCoins(5, 3) for day in days},
        "addresses": {day: ONE_ADDRESS for day in days},
        "forecasts": ONE_FORECAST,
        "second_forecasts": ONE_FORECAST,
        "records": [
            {"timestamp": day, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5,
             "volume": 3.0}
            for day in days
        ],
    }


def test_the_catalogue_records_when_it_was_written():
    """The one figure here that is about the run rather than about the data.

    A reader cannot tell a live sync from a dead one by looking at the last
    day covered: a page read an hour into a young day and a page abandoned a
    week ago both end on a day that is not today. Nor from the `last-modified`
    header, which on GitHub Pages is the time the site was deployed and moves
    whenever anything at all is pushed.
    """
    at = datetime(2026, 12, 23, 21, 0, 36, tzinfo=timezone.utc)
    built = catalog.build(**_fixtures(), written=at)
    assert built["generated"] == "2026-12-23T21:00:36Z"


def test_the_clock_is_given_rather_than_read():
    """Built twice, the same bytes -- which is what every byte-for-byte test
    of the catalogue and its page rests on."""
    at = datetime(2026, 12, 23, 21, 0, 36, tzinfo=timezone.utc)
    once = catalog.build(**_fixtures(), written=at)
    twice = catalog.build(**_fixtures(), written=at)
    assert json.dumps(once, sort_keys=True) == json.dumps(twice, sort_keys=True)


def test_the_builder_cannot_invent_a_time():
    """There is no default clock to fall back to, by design.

    The builder reads the datasets; it does not write them, so it does not
    know when they arrived. A default would be a wrong answer that looks
    exactly like a right one -- which is how a merge on 2026-12-24 came to
    publish a stamp a day behind its data.
    """
    with pytest.raises(TypeError):
        catalog.build(**_fixtures())


def test_a_rebuild_keeps_the_stamp_of_the_data_it_describes(
    tmp_path, monkeypatch, sample
):
    """Rebuilding the descriptions is not a sync, and may not look like one.

    A merge takes the datasets from `main`, which owns them, and leaves this
    file to be regenerated from them. The data was written by that sync, not
    by the regeneration, so the regeneration carries that sync's time
    forward instead of stamping the moment somebody ran the command.
    """
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({**sample, "generated": "2026-12-24T16:00:30Z"}))

    seen = {}

    def built(*, written):
        seen["written"] = written
        return {**sample, "generated": written.strftime(catalog.STAMP_FORMAT)}

    monkeypatch.setattr(catalog, "build", built)
    written = catalog.publish(path, tmp_path / "schema")

    assert seen["written"] == datetime(2026, 12, 24, 16, 0, 30, tzinfo=timezone.utc)
    assert written["generated"] == "2026-12-24T16:00:30Z"


def test_the_pass_that_wrote_the_data_overrides_what_is_there(
    tmp_path, monkeypatch, sample
):
    """The sync is the one caller that may say the data is new, and does."""
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({**sample, "generated": "2026-12-24T16:00:30Z"}))
    monkeypatch.setattr(
        catalog, "build",
        lambda *, written: {**sample, "generated": written.strftime(catalog.STAMP_FORMAT)},
    )

    at = datetime(2026, 12, 25, 9, 30, 0, tzinfo=timezone.utc)
    assert catalog.publish(path, tmp_path / "schema", written=at)["generated"] == (
        "2026-12-25T09:30:00Z"
    )


def test_a_built_catalogue_and_a_clock_are_not_both_accepted(tmp_path, sample):
    """One of the two would have to win silently, and the file would not say
    which -- the shape of the fault this whole argument exists to prevent."""
    with pytest.raises(TypeError, match="already carries the time"):
        catalog.publish(
            tmp_path / "catalog.json", tmp_path / "schema",
            catalogue=sample, written=WRITTEN,
        )


def test_a_catalogue_with_no_stamp_is_an_error_rather_than_a_guess(tmp_path, sample):
    """Nothing downstream could tell a guess from the truth, so there is none."""
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({key: value for key, value in sample.items()
                                if key != "generated"}))

    with pytest.raises(ValueError, match="when its datasets were written"):
        catalog.carried_over(path)


@pytest.fixture
def far_from_utc(monkeypatch):
    """Run as if the machine's clock were fourteen hours from UTC."""
    monkeypatch.setenv("TZ", "Pacific/Kiritimati")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_the_stamp_is_carried_as_utc(tmp_path, sample, far_from_utc):
    """It is written with a Z and must be read back as one, or local time
    leaks in where the two meet.

    The machine's zone is forced away from UTC because on a machine already
    set to UTC a stamp parsed as local and a stamp parsed as UTC are the
    same instant, and this test would pass for a reason that does not
    travel to the machine the sync actually runs on.
    """
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({**sample, "generated": "2026-12-24T16:00:30Z"}))

    assert catalog.carried_over(path) == datetime(
        2026, 12, 24, 16, 0, 30, tzinfo=timezone.utc
    )


def test_the_time_written_is_utc_whatever_clock_was_handed_in():
    """A sync running on a machine set to local time would otherwise publish
    an hour that means nothing without knowing which machine wrote it."""
    somewhere = timezone(timedelta(hours=+5, minutes=30))
    at = datetime(2026, 12, 24, 2, 30, 36, tzinfo=somewhere)
    built = catalog.build(**_fixtures(), written=at)
    assert built["generated"] == "2026-12-23T21:00:36Z"
    assert built["generated"].endswith("Z")


def test_every_dataset_is_described(sample):
    files = [entry["file"] for entry in sample["datasets"]]
    assert files == [
        "daily_amounts.json", "daily_tx_size.json", "daily_fees.json", "daily_coins.json",
        "daily_addresses.json", "daily_price.json", "daily_range_forecast.json",
        "daily_range_forecast_2.json",
    ]
    for entry in sample["datasets"]:
        assert entry["meaning"]
        assert entry["produced_by"]
        assert entry["source"]
        assert entry["fields"]
        assert entry["timezone"] == "UTC"
        assert entry["day_boundary"]
        assert entry["surprises"]


def test_every_field_carries_a_unit(sample):
    for entry in sample["datasets"]:
        for field in entry["fields"]:
            assert field["unit"], f"{entry['file']}: {field['name']} has no unit"
            assert field["what"], f"{entry['file']}: {field['name']} says nothing"


def test_coverage_is_read_and_not_typed(sample):
    """Change the data, and the coverage changes with it."""
    amounts = sample["datasets"][0]
    assert amounts["coverage"] == {
        "first_day": "2024-04-01", "last_day": "2024-04-30", "days": 30,
    }

    shorter = catalog.build(
        totals={"2024-04-01": 5.0},
        buckets={"2024-04-01": [0] * len(daily_tx_size.BUCKET_LABELS)},
        fees={"2024-04-01": daily_fees.DayFees(0.0, None)},
        coins={"2024-04-01": DayCoins(1, 0)},
        addresses={"2024-04-01": ONE_ADDRESS},
        forecasts=ONE_FORECAST,
        second_forecasts=ONE_FORECAST,
        records=[{"timestamp": "2024-04-01", "open": 1.0, "high": 1.0, "low": 1.0,
                  "close": 1.0, "volume": 0.0}],
        written=WRITTEN,
    )
    assert shorter["datasets"][0]["coverage"]["days"] == 1


def test_the_bands_described_are_the_bands_published(sample):
    """The labels in the catalogue are the dataset's own, not a copy of them."""
    described = [
        field["name"] for field in sample["datasets"][1]["fields"]
        if field["name"] != "date"
    ]
    assert described == list(daily_tx_size.BUCKET_LABELS)


def test_the_columns_described_are_the_columns_published(sample):
    addresses = sample["datasets"][4]
    assert [field["name"] for field in addresses["fields"]] == list(daily_addresses.HEADER)
    assert addresses["fields"][5]["what"] == (
        "addresses that held at least 100,000,000 satoshi and under 1,000,000,000 satoshi"
    )


def test_the_schema_tells_a_number_of_addresses_from_an_amount(sample):
    """Half of the columns count and half are BTC, and only a schema can say which."""
    schema = catalog.schemas(sample)["daily_addresses.schema.json"]
    row = ["2024-04-01", 1, *[0] * 7, 0.5, *[0] * 7]
    jsonschema.validate([list(daily_addresses.HEADER), row], schema)
    row[1] = 1.5
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate([list(daily_addresses.HEADER), row], schema)


def test_the_forecasts_are_described_by_the_rule_that_makes_them(sample):
    forecast = sample["datasets"][6]
    rule = next(said for said in forecast["surprises"] if "never changes" in said)
    for chance in daily_range_forecast.CHANCES.values():
        assert f"{chance:.2f} for a " in rule
    assert any(daily_range_forecast.SCORED_FROM in said for said in forecast["surprises"])

    schema = catalog.schemas(sample)["daily_range_forecast.schema.json"]
    row = {"date": "2026-12-30", "chance": 0.41, "further": None}
    jsonschema.validate([row], schema)
    for wrong in ({"chance": 0.5}, {"further": 1}, {"extra": 1}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate([{**row, **wrong}], schema)


def test_the_second_rule_is_described_by_its_own_numbers(sample):
    forecast = sample["datasets"][7]
    rule = next(said for said in forecast["surprises"] if "never changes" in said)
    assert "z = 0.40 + 0.49 d1 + 1.89 d7 + 0.69 d28, less 1.42 on a Saturday" in rule
    assert any(daily_range_forecast_2.SCORED_FROM in said for said in forecast["surprises"])

    schema = catalog.schemas(sample)["daily_range_forecast_2.schema.json"]
    row = {"date": "2026-12-30", "chance": 0.4321, "further": None}
    jsonschema.validate([row], schema)
    for wrong in ({"chance": 1.5}, {"chance": "0.4"}, {"further": 1}, {"extra": 1}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate([{**row, **wrong}], schema)


def test_the_price_is_labelled_and_not_licensed(sample):
    price = sample["datasets"][5]
    assert price["license"] == "NOASSERTION"
    assert price["license_note"] == catalog.PRICE_TERMS
    for forecast in sample["datasets"][6:]:
        assert forecast["license"] == "NOASSERTION"
        assert catalog.PRICE_TERMS in forecast["license_note"]
    for entry in sample["datasets"][:5]:
        assert entry["license"] == "CC0-1.0"
        assert "license_note" not in entry


def test_every_dataset_says_what_it_is_about(sample):
    """Keywords are what a search is made of, so an empty list is invisible."""
    for entry in sample["datasets"]:
        words = entry["keywords"]
        assert words, f"{entry['file']} is about nothing"
        assert all(isinstance(word, str) and word for word in words), entry["file"]
        assert len(set(words)) == len(words), f"{entry['file']} repeats a keyword"


def test_no_keyword_claims_what_the_licence_and_the_source_deny(sample):
    """The two words that would be a false claim rather than a poor one.

    A keyword is read by a search engine as a statement about the dataset. The
    price is not on the chain and is not ours to give away, so "on-chain data"
    and "open data" are wrong there in the two ways this project cares about
    most -- and they are exactly the words that a shared list of keywords,
    written once for all of them, would have put there.
    """
    *ours, price, first, second = sample["datasets"]
    for entry in ours:
        assert "on-chain data" in entry["keywords"], entry["file"]
        assert "open data" in entry["keywords"], entry["file"]
    for entry in (price, first, second):
        assert "on-chain data" not in entry["keywords"]
        assert "open data" not in entry["keywords"]
        assert "Binance" in entry["keywords"]


def test_a_halving_inside_the_coverage_is_notable(sample):
    """The day a reader goes looking for is the day the catalogue answers."""
    *described, first, second = sample["datasets"]
    assert first["notable_days"] == second["notable_days"] == [], "a chance has no usual level"
    for entry in described:
        days = [note["day"] for note in entry["notable_days"]]
        assert "2024-04-20" in days, entry["file"]


def test_a_notable_day_says_what_the_data_shows(sample):
    amounts = sample["datasets"][0]
    note = next(n for n in amounts["notable_days"] if n["day"] == "2024-04-20")
    assert "fourth halving" in note["note"]
    assert "1,000" in note["note"], "the day's own value is not in the note"
    assert "transactions against" in note["note"]


def test_the_unfinished_last_day_is_never_notable():
    """Otherwise today is an outlier every morning, for ever.

    A part-day is a low day by construction. The dataset's final row is the
    one that may still be filling, so it is not a candidate however far it
    sits from its neighbours.
    """
    days = [f"2024-01-{day:02d}" for day in range(1, 32)]
    totals = {day: 1000.0 for day in days}
    totals[days[-1]] = 1.0
    built = catalog.build(
        totals=totals,
        buckets={day: [1] * len(daily_tx_size.BUCKET_LABELS) for day in days},
        fees={day: daily_fees.DayFees(2.0, 1.5) for day in days},
        coins={day: DayCoins(5, 3) for day in days},
        addresses={day: ONE_ADDRESS for day in days},
        forecasts=ONE_FORECAST,
        second_forecasts=ONE_FORECAST,
        records=[{"timestamp": day, "open": 1.0, "high": 1.0, "low": 1.0,
                  "close": 1.0, "volume": 0.0} for day in days],
        written=WRITTEN,
    )
    named = [note["day"] for note in built["datasets"][0]["notable_days"]]
    assert days[-1] not in named


def test_how_the_notable_days_were_chosen_is_written_down(sample):
    """A list nobody can regenerate is a list nobody can check."""
    assert str(catalog.WINDOW) in sample["notable_days_how_chosen"]
    assert "halv" in sample["notable_days_how_chosen"]


def test_the_catalogue_is_written_deterministically(tmp_path, sample):
    first = tmp_path / "one.json"
    second = tmp_path / "two.json"
    catalog.publish(first, tmp_path / "s1", catalogue=sample)
    catalog.publish(second, tmp_path / "s2", catalogue=sample)
    assert first.read_bytes() == second.read_bytes()


def test_publishing_writes_a_schema_for_every_dataset(tmp_path, sample):
    catalog.publish(tmp_path / "catalog.json", tmp_path / "schema", catalogue=sample)
    written = sorted(path.name for path in (tmp_path / "schema").iterdir())
    assert written == [
        "daily_addresses.schema.json",
        "daily_amounts.schema.json",
        "daily_coins.schema.json",
        "daily_fees.schema.json",
        "daily_price.schema.json",
        "daily_range_forecast.schema.json",
        "daily_range_forecast_2.schema.json",
        "daily_tx_size.schema.json",
    ]


# --- the published files ----------------------------------------------------


def _published(name):
    with open(DATASETS / name, encoding="utf-8") as handle:
        return json.load(handle)


@pytest.mark.parametrize(
    "dataset",
    ["daily_amounts.json", "daily_tx_size.json", "daily_fees.json", "daily_coins.json",
     "daily_addresses.json", "daily_price.json", "daily_range_forecast.json",
     "daily_range_forecast_2.json"],
)
def test_each_published_dataset_matches_its_published_schema(dataset):
    """The check the schemas exist for.

    Against the files as committed, not against a fixture: a schema that only
    ever meets its own test data has never met the dataset.
    """
    schema = _published(f"schema/{dataset.replace('.json', '.schema.json')}")
    jsonschema.validate(_published(dataset), schema)


def test_the_published_catalogue_describes_the_published_datasets():
    catalogue = catalog.load()
    for entry in catalogue["datasets"]:
        data = _published(entry["file"])
        assert data, entry["file"]
    assert {entry["file"] for entry in catalogue["datasets"]} == {
        path.name for path in DATASETS.glob("*.json") if path.name != "catalog.json"
    }


def test_the_published_coverage_is_the_coverage_of_the_published_files():
    """The figure most likely to go stale, checked against the file itself."""
    catalogue = catalog.load()
    amounts = _published("daily_amounts.json")
    described = next(
        entry for entry in catalogue["datasets"] if entry["file"] == "daily_amounts.json"
    )
    assert described["coverage"]["days"] == len(amounts)
    assert described["coverage"]["first_day"] == min(amounts)
    assert described["coverage"]["last_day"] == max(amounts)


def test_the_price_terms_are_worded_the_one_way():
    """The sentence is fixed, and the catalogue is now a fifth place it lives.

    Softening it anywhere would be a licence claim over data that is not ours,
    so every copy is held to one wording.
    """
    import re

    flat = lambda text: re.sub(r"\s+", " ", text)
    for name in ["LICENSE", "LICENSE-DATA", "README.md", "CITATION.cff"]:
        text = flat((REPO_ROOT / name).read_text("utf-8"))
        assert catalog.PRICE_TERMS in text, f"{name} does not carry the price terms"

    catalogue = catalog.load()
    price = next(
        entry for entry in catalogue["datasets"] if entry["file"] == "daily_price.json"
    )
    assert price["license_note"] == catalog.PRICE_TERMS


def test_the_catalogue_and_the_readme_agree_on_the_licences():
    """Asked for by the brief that opened this step.

    The README's table is what a person reads and the catalogue is what a
    machine reads, and the two saying different things is worse than either
    saying nothing.
    """
    readme = (REPO_ROOT / "README.md").read_text("utf-8")
    for entry in catalog.load()["datasets"]:
        assert entry["license"] in readme, (
            f"README.md never names {entry['license']}, which the catalogue "
            f"gives for {entry['file']}"
        )


def test_a_note_never_claims_a_fall_the_figure_contradicts():
    """A clause about direction has to agree with the ratio it follows.

    The first version appended "so the fall in value is not a fall in
    activity" to every halving, including two whose value rose. The figure and
    the sentence beside it then said opposite things, in a file whose whole
    purpose is to be trusted without reading the code that wrote it.
    """
    catalogue = catalog.load(DATASETS / "catalog.json")
    for entry in catalogue["datasets"]:
        for note in entry["notable_days"]:
            text = note["note"]
            match = re.search(r"(\d+\.\d+) (times the|of the) usual level", text)
            assert match, f"{entry['file']} {note['day']}: no ratio in {text!r}"
            times = float(match.group(1))
            rose = match.group(2) == "times the"
            assert rose == (times >= 1), f"{entry['file']} {note['day']}: {text!r}"
            if "the fall in value" in text:
                assert not rose, (
                    f"{entry['file']} {note['day']} calls it a fall at "
                    f"{times} times the usual level: {text!r}"
                )
            if "the rise in value" in text:
                assert rose, (
                    f"{entry['file']} {note['day']} calls it a rise at "
                    f"{times} of the usual level: {text!r}"
                )


def test_the_bands_cover_every_transaction_without_overlapping():
    """The catalogue licenses a sum, so the sum has to be licensed.

    Every agent in spike 10.7 had to divide by a day's transaction count, and
    none is published: each summed the eight bands and said, correctly, that
    this was an inference rather than a read. The catalogue now states that
    the bands are exhaustive, which turns the inference into a read -- and a
    stated claim about the bounds is one that can be checked against them.
    """
    catalogue = catalog.load(DATASETS / "catalog.json")
    entry = next(one for one in catalogue["datasets"]
                 if one["file"] == daily_tx_size.DAILY_TX_SIZE_JSON.name)

    assert "exhaustive" in entry["shape"], "the catalogue no longer claims it"

    bounds = []
    for field in entry["fields"]:
        if field["unit"] != "transactions":
            continue
        low = re.search(r"at least ([\d,]+) satoshi", field["what"])
        high = re.search(r"under ([\d,]+) satoshi", field["what"])
        assert low, f"{field['name']}: no lower bound in {field['what']!r}"
        bounds.append((
            int(low.group(1).replace(",", "")),
            int(high.group(1).replace(",", "")) if high else None,
        ))

    assert len(bounds) == 8, f"{len(bounds)} bands described, not 8"
    assert bounds[0][0] == 0, f"the first band starts at {bounds[0][0]}, not 0"
    assert bounds[-1][1] is None, "the last band is bounded above"
    for (_, upper), (lower, _) in zip(bounds, bounds[1:]):
        assert upper is not None, "a band in the middle is unbounded above"
        assert upper == lower, f"a gap or an overlap between {upper} and {lower}"


def test_the_archive_doi_is_one_doi_said_in_three_places():
    """The DOI is read by three different things, so a test holds them level.

    `CITATION.cff` is what a citation tool reads, the README is what a person
    reads, and the catalogue is what the page's markup is generated from. A
    DOI that is right in two of them is a citation that leads somewhere else.
    """
    assert catalog.ARCHIVE_URL.endswith(catalog.ARCHIVE_DOI)
    assert catalog.ARCHIVE_DOI.startswith("10.")

    for name in ["CITATION.cff", "README.md"]:
        text = (REPO_ROOT / name).read_text("utf-8")
        assert catalog.ARCHIVE_DOI in text, f"{name} does not name the archive"

    assert catalog.load()["archive"] == catalog.ARCHIVE_URL


def test_a_copy_elsewhere_is_named_only_where_there_is_one(sample):
    """A copy on another host is a copy published under a licence.

    The series this project grants nothing over is published nowhere else, and
    a dataset nobody has uploaded yet has no copy either. The catalogue says so
    by listing none rather than by omitting the key.

    Checked on a catalogue built now as well as on the committed one: the
    committed file is rewritten by the hourly sync, so a change to the rule
    that only showed up there would be a wrong claim published before any test
    noticed.
    """
    for entry in sample["datasets"] + catalog.load()["datasets"]:
        mirrors = entry["mirrors"]
        if entry["license"] == catalog.NOT_OURS:
            assert mirrors == [], f"{entry['file']} is not ours to copy elsewhere"
            continue
        if entry["file"] not in catalog.MIRRORED:
            assert mirrors == [], f"{entry['file']} names a copy nobody made"
            continue

        assert mirrors, f"{entry['file']} names no copy"
        for mirror in mirrors:
            assert mirror["host"]
            assert mirror["url"].startswith(catalog.MIRROR_BASE)
            assert mirror["url"].endswith(entry["file"].removesuffix(".json"))
