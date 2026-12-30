"""Tests for the two phases and the command line that runs them.

The steps themselves are tested where they live; what matters here is which of
them run, in what order, and with what arguments. So each step is replaced by a
stand-in that records its call -- no drive, no network.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from datagen import (
    __main__,
    amounts_database,
    balances_database,
    daily_addresses,
    daily_amounts,
    daily_coins,
    daily_fees,
    daily_price,
    daily_range_forecast,
    daily_range_forecast_2,
    daily_tx_size,
    main_chain,
    pipeline,
    shared_transactions,
    spending_databases,
    tx_size_database,
)


@pytest.fixture
def calls(monkeypatch):
    """Replace every step with a stand-in, and record the order they run in."""
    recorded: list[tuple[str, bool | None]] = []

    def record(name, result):
        def _step(*, verbose=None, **_):
            recorded.append((name, verbose))
            return result

        return _step

    chain = main_chain.Summary(stored=3, counted=2, top_height=2, tip_height=2)
    monkeypatch.setattr(
        "datagen.block_files.parse_pending", record("parse", ["blk00000.dat"])
    )
    monkeypatch.setattr("datagen.main_chain.rebuild", record("chain", chain))
    monkeypatch.setattr(
        "datagen.shared_transactions.settle",
        record("shared", shared_transactions.Settled({"a": 7})),
    )
    monkeypatch.setattr(
        "datagen.amounts_database.update",
        record("amounts db", amounts_database.Update(processed=["a"], skipped=[])),
    )
    monkeypatch.setattr(
        "datagen.tx_size_database.update",
        record("tx size db", tx_size_database.Update(processed=[], skipped=["a"])),
    )
    monkeypatch.setattr(
        "datagen.spending_databases.update",
        record("spending dbs", spending_databases.Update(processed=["a"], skipped=[])),
    )
    monkeypatch.setattr(
        "datagen.balances_database.update",
        record("balances db", balances_database.Update(processed=["a"], days=3)),
    )
    monkeypatch.setattr(
        "datagen.daily_addresses.publish",
        record("addresses json", {f"2020-01-0{day}": None for day in (1, 2, 3, 4, 5)}),
    )
    monkeypatch.setattr(
        "datagen.daily_fees.publish",
        record("fees json", {f"2020-01-0{day}": None for day in (1, 2, 3)}),
    )
    monkeypatch.setattr(
        "datagen.daily_coins.publish",
        record("coins json", {f"2020-01-0{day}": None for day in (1, 2, 3, 4)}),
    )
    monkeypatch.setattr(
        "datagen.daily_amounts.publish", record("amounts json", {"2020-01-01": 1.0})
    )
    monkeypatch.setattr(
        "datagen.daily_tx_size.publish",
        record("tx size json", {"2020-01-01": [0] * 8, "2020-01-02": [0] * 8}),
    )
    monkeypatch.setattr(
        "datagen.daily_price.update", record("price json", [{"timestamp": "2020-01-01"}])
    )
    monkeypatch.setattr(
        "datagen.daily_range_forecast.publish",
        record("forecast json", {f"2020-01-0{day}": None for day in range(1, 7)}),
    )
    monkeypatch.setattr(
        "datagen.daily_range_forecast_2.publish",
        record("second forecast json", {f"2020-01-0{day}": None for day in range(1, 8)}),
    )
    monkeypatch.setattr(
        "datagen.catalog.publish",
        record("catalog", {"datasets": [{"file": "a"}, {"file": "b"}, {"file": "c"}]}),
    )
    monkeypatch.setattr(
        "datagen.catalog_page.publish", record("catalog page", "<!doctype html>")
    )
    return recorded


def names(calls):
    return [name for name, _ in calls]


def _stamp_recorder(monkeypatch):
    """Replace `catalog.publish` with one that records the clock it was given."""
    recorded: dict[str, datetime | None] = {}

    def publish(*, catalogue=None, written=None, **_):
        recorded["written"] = written
        return {"datasets": []}

    monkeypatch.setattr("datagen.catalog.publish", publish)
    return recorded


# --- the first phase --------------------------------------------------------


def test_the_databases_are_brought_up_to_date_in_order(calls):
    """Each step needs what the one before it wrote."""
    pipeline.update_databases(verbose=False)

    assert names(calls) == ["parse", "chain", "shared", "amounts db", "tx size db", "spending dbs", "balances db"]


def test_the_first_phase_reports_what_each_step_did(calls):
    result = pipeline.update_databases(verbose=False)

    assert result.parsed == ["blk00000.dat"]
    assert result.chain.counted == 2
    assert result.shared.moved == {"a": 7}
    assert result.amounts.processed == ["a"]
    assert result.tx_sizes.unchanged == 1
    assert result.spending.processed == ["a"]
    assert result.balances.days == 3


def test_the_first_phase_does_not_publish_anything(calls):
    pipeline.update_databases(verbose=False)

    assert "amounts json" not in names(calls)
    assert "price json" not in names(calls)


# --- the second phase -------------------------------------------------------


def test_the_price_dataset_is_fetched_after_the_on_chain_ones(calls):
    """A failed request must not hold back the on-chain datasets."""
    pipeline.publish_datasets(verbose=False)

    assert names(calls) == [
        "amounts json", "tx size json", "fees json", "coins json", "addresses json",
        "price json", "forecast json", "second forecast json", "catalog", "catalog page",
    ]


def test_a_failed_price_fetch_leaves_the_on_chain_datasets_published(monkeypatch, calls):
    monkeypatch.setattr(
        "datagen.daily_price.update",
        lambda **_: (_ for _ in ()).throw(RuntimeError("no network")),
    )

    with pytest.raises(RuntimeError, match="no network"):
        pipeline.publish_datasets(verbose=False)

    assert names(calls) == ["amounts json", "tx size json", "fees json", "coins json", "addresses json"]


def test_the_second_phase_reports_how_many_days_each_dataset_holds(calls):
    result = pipeline.publish_datasets(verbose=False)

    assert result == pipeline.Datasets(
        amount_days=1, tx_size_days=2, fee_days=3, coin_days=4, address_days=5,
        price_days=1, forecast_days=6, second_forecast_days=7, catalogued=3
    )


def test_the_catalogue_is_told_when_the_datasets_were_written(monkeypatch, calls):
    """This pass writes the datasets, so this pass owns the stamp.

    Everything else that rebuilds the catalogue describes data somebody else
    wrote and carries that time forward. If the clock were read there too,
    a regeneration would be indistinguishable from a sync and the figure
    would stop meaning anything.
    """
    stamped = _stamp_recorder(monkeypatch)

    before = datetime.now(timezone.utc)
    pipeline.publish_datasets(verbose=False)

    assert before <= stamped["written"] <= datetime.now(timezone.utc)


def test_the_clock_may_be_handed_in_so_a_run_can_be_reproduced(monkeypatch, calls):
    stamped = _stamp_recorder(monkeypatch)
    at = datetime(2026, 12, 24, 16, 0, 30, tzinfo=timezone.utc)

    pipeline.publish_datasets(verbose=False, written=at)

    assert stamped["written"] == at


def test_the_second_phase_touches_no_database(calls):
    pipeline.publish_datasets(verbose=False)

    assert "parse" not in names(calls)
    assert "amounts db" not in names(calls)


def test_each_dataset_is_written_where_its_module_says(calls, capsys):
    pipeline.publish_datasets(verbose=True)

    printed = capsys.readouterr().out
    assert daily_amounts.DEFAULT_PATH in printed
    assert daily_tx_size.DEFAULT_PATH in printed
    assert daily_fees.DEFAULT_PATH in printed
    assert daily_coins.DEFAULT_PATH in printed
    assert daily_addresses.DEFAULT_PATH in printed
    assert daily_price.DEFAULT_PATH in printed
    assert daily_range_forecast.DEFAULT_PATH in printed
    assert daily_range_forecast_2.DEFAULT_PATH in printed


def test_nothing_is_printed_when_quiet(calls, capsys):
    pipeline.publish_datasets(verbose=False)

    assert capsys.readouterr().out == ""


# --- the command line -------------------------------------------------------


def test_both_phases_run_when_no_phase_is_named(calls):
    assert __main__.main(["--quiet"]) == 0

    assert names(calls) == [
        "parse", "chain", "shared", "amounts db", "tx size db", "spending dbs", "balances db",
        "amounts json", "tx size json", "fees json", "coins json", "addresses json",
        "price json", "forecast json", "second forecast json", "catalog", "catalog page",
    ]


def test_only_the_databases_are_updated_when_asked(calls):
    __main__.main(["databases", "--quiet"])

    assert names(calls) == ["parse", "chain", "shared", "amounts db", "tx size db", "spending dbs", "balances db"]


def test_only_the_datasets_are_published_when_asked(calls):
    __main__.main(["datasets", "--quiet"])

    assert names(calls) == [
        "amounts json", "tx size json", "fees json", "coins json", "addresses json",
        "price json", "forecast json", "second forecast json", "catalog", "catalog page",
    ]


def test_progress_is_printed_unless_quiet_is_asked_for(calls):
    __main__.main(["databases"])

    assert calls[0] == ("parse", True)


def test_quiet_silences_both_phases(calls, capsys):
    """The writers print nothing themselves, so the phase has to stay quiet too."""
    __main__.main(["--quiet"])

    assert ("parse", False) in calls
    assert ("amounts db", False) in calls
    assert capsys.readouterr().out == ""


def test_the_number_of_files_at_once_reaches_the_parse(monkeypatch, calls):
    asked = []
    monkeypatch.setattr("datagen.block_files.parse_pending", lambda **given: asked.append(given))

    __main__.main(["databases", "--quiet", "--at-once", "2"])
    __main__.main(["databases", "--quiet"])

    assert [given["at_once"] for given in asked] == [2, 1]


@pytest.mark.parametrize("step", ["spending_databases", "balances_database"])
def test_the_databases_are_read_as_many_at_once_as_the_files(monkeypatch, calls, step):
    asked = []
    monkeypatch.setattr(f"datagen.{step}.update", lambda **given: asked.append(given["at_once"]))

    __main__.main(["databases", "--quiet", "--at-once", "2"])

    assert asked == [2]


def test_no_files_at_once_is_refused(calls):
    with pytest.raises(SystemExit):
        __main__.main(["databases", "--at-once", "0"])

    assert calls == []


def test_an_unknown_phase_is_refused(calls):
    """A typo must not silently run both phases on the real drives."""
    with pytest.raises(SystemExit) as exit_code:
        __main__.main(["dtabases"])

    assert exit_code.value.code == 2
    assert calls == []
