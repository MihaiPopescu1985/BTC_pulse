"""Tests for the dataset and hardware locations."""
from __future__ import annotations

from pathlib import Path

import pytest

from datagen import paths


# --- the datasets, which follow the repository ------------------------------


def test_the_datasets_sit_beside_the_subprojects():
    assert paths.DATASETS_DIR == paths.REPO_ROOT / "datasets"
    assert paths.DATASETS_DIR.name == "datasets"


@pytest.mark.parametrize(
    "constant, filename",
    [
        ("DAILY_PRICE_JSON", "daily_price.json"),
        ("DAILY_AMOUNTS_JSON", "daily_amounts.json"),
        ("DAILY_TX_SIZE_JSON", "daily_tx_size.json"),
        ("DAILY_FEES_JSON", "daily_fees.json"),
        ("DAILY_COINS_JSON", "daily_coins.json"),
        ("DAILY_ADDRESSES_JSON", "daily_addresses.json"),
        ("DAILY_RANGE_FORECAST_JSON", "daily_range_forecast.json"),
        ("DAILY_RANGE_FORECAST_2_JSON", "daily_range_forecast_2.json"),
    ],
)
def test_each_dataset_is_named_after_its_file(constant, filename):
    path = getattr(paths, constant)

    assert path.parent == paths.DATASETS_DIR
    assert path.name == filename


def test_the_published_datasets_are_present():
    missing = [
        path.name
        for path in (paths.DAILY_PRICE_JSON, paths.DAILY_AMOUNTS_JSON,
                     paths.DAILY_TX_SIZE_JSON, paths.DAILY_FEES_JSON, paths.DAILY_COINS_JSON,
                     paths.DAILY_ADDRESSES_JSON, paths.DAILY_RANGE_FORECAST_JSON,
                     paths.DAILY_RANGE_FORECAST_2_JSON)
        if not path.is_file()
    ]

    assert not missing, f"the published datasets are committed, but these are absent: {missing}"


# --- the configured directories ---------------------------------------------


def test_the_defaults_are_this_machine(monkeypatch):
    monkeypatch.delenv(paths.BLOCKS_DIR_VARIABLE, raising=False)
    monkeypatch.delenv(paths.DATABASE_DIR_VARIABLE, raising=False)

    assert paths.blocks_dir() == paths.DEFAULT_BLOCKS_DIR
    assert paths.database_dir() == paths.DEFAULT_DATABASE_DIR


def test_the_blocks_directory_can_be_pointed_elsewhere(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.BLOCKS_DIR_VARIABLE, str(tmp_path))

    assert paths.blocks_dir() == tmp_path


def test_the_database_directory_can_be_pointed_elsewhere(monkeypatch, tmp_path):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))

    assert paths.database_dir() == tmp_path


def test_an_empty_variable_falls_back_to_the_default(monkeypatch):
    """An exported but unset variable must not resolve the directory to "."."""
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, "")

    assert paths.database_dir() == paths.DEFAULT_DATABASE_DIR


def test_the_environment_is_read_on_call_not_at_import(monkeypatch, tmp_path):
    """Otherwise pointing these elsewhere would need the module reloaded."""
    first = paths.database_dir()
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))

    assert paths.database_dir() == tmp_path != first


# --- what lives inside the database directory -------------------------------


@pytest.mark.parametrize(
    "accessor, filename",
    [("crawl_binary", "crawl"), ("amounts_db", "btc_amounts.db"),
     ("fees_db", "btc_fees.db"), ("coins_db", "btc_coins.db"),
     ("coin_age_db", "btc_coin_age.db"),
     ("chain_db", "chain.db")],
)
def test_the_database_files_follow_the_configured_directory(
    monkeypatch, tmp_path, accessor, filename
):
    monkeypatch.setenv(paths.DATABASE_DIR_VARIABLE, str(tmp_path))

    assert getattr(paths, accessor)() == tmp_path / filename


# --- requiring a directory --------------------------------------------------


def test_an_existing_directory_is_returned_unchanged(tmp_path):
    assert paths.require_dir(tmp_path, variable="DATAGEN_ANYTHING") == tmp_path


def test_a_missing_directory_names_the_variable_to_change(tmp_path):
    absent = tmp_path / "not-mounted"

    with pytest.raises(FileNotFoundError, match="Set DATAGEN_DATABASE_DIR to the right location"):
        paths.require_dir(absent, variable=paths.DATABASE_DIR_VARIABLE)


def test_a_file_is_not_accepted_as_a_directory(tmp_path):
    file_path = tmp_path / "chain.db"
    file_path.write_text("not a directory", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="is not a directory"):
        paths.require_dir(file_path, variable=paths.BLOCKS_DIR_VARIABLE)


def test_requiring_is_not_done_at_import():
    """Every dataset reader imports this module and needs only the datasets.

    Checking the external mounts on import would make all of them fail whenever
    the drives are not attached.
    """
    import importlib

    importlib.reload(paths)  # no exception even though the mounts may be absent
