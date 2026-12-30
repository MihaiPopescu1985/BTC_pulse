"""Run the two phases of data generation, in order.

The first phase brings the databases up to date with the block files; the
second publishes the datasets from the databases. They are separate because
only the first needs the drives, and only the second needs the network.

This is the one module that reaches across the others; everything else here
stays independent of its neighbours.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

from datagen import (
    amounts_database,
    balances_database,
    block_files,
    catalog,
    catalog_page,
    daily_addresses,
    daily_amounts,
    daily_coins,
    daily_fees,
    daily_price,
    daily_range_forecast,
    daily_range_forecast_2,
    daily_tx_size,
    main_chain,
    shared_transactions,
    spending_databases,
    tx_size_database,
)


class Databases(NamedTuple):
    """What the first phase did, so a caller can check rather than read output."""

    parsed: list[Path]
    chain: main_chain.Summary
    shared: shared_transactions.Settled
    amounts: amounts_database.Update
    tx_sizes: tx_size_database.Update
    spending: spending_databases.Update
    balances: balances_database.Update


class Datasets(NamedTuple):
    """How many records each published dataset holds."""

    amount_days: int
    tx_size_days: int
    fee_days: int
    coin_days: int
    address_days: int
    price_days: int
    forecast_days: int
    second_forecast_days: int
    catalogued: int


def update_databases(*, at_once: int = 1, verbose: bool = True) -> Databases:
    """Parse new block files, resolve the main chain, then aggregate.

    Args:
        at_once: how many files to load, and databases to read, at the same time.
        verbose: print progress.

    Returns:
        What each step did.
    """
    parsed = block_files.parse_pending(at_once=at_once, verbose=verbose)
    chain = main_chain.rebuild(verbose=verbose)
    shared = shared_transactions.settle(verbose=verbose)
    amounts = amounts_database.update(verbose=verbose)
    tx_sizes = tx_size_database.update(verbose=verbose)
    spending = spending_databases.update(at_once=at_once, verbose=verbose)
    # Last, because it takes the main chain as settled and stops if it changes.
    balances = balances_database.update(at_once=at_once, verbose=verbose)
    return Databases(
        parsed=parsed, chain=chain, shared=shared, amounts=amounts, tx_sizes=tx_sizes,
        spending=spending, balances=balances,
    )


def publish_datasets(
    *, verbose: bool = True, written: datetime | None = None
) -> Datasets:
    """Write the datasets from the databases and from Binance.

    The price dataset is fetched last, so a failed request leaves the
    on-chain datasets published rather than holding them back. The range
    forecasts come after it, because they are made from the prices.

    The catalogue is written after all of them, because it reads them: it is a
    description of what was just published, and describing a file before
    writing it would describe the one before. The page stating the catalogue
    comes last for the same reason, and from the catalogue just written rather
    than from the file, so the two cannot disagree even for a moment.

    The clock is read here and nowhere else, because this is the one pass
    that writes the datasets and so the one place that knows when they were
    written. `catalog.publish` is told, rather than guessing; every other
    caller of it carries forward what this pass left behind.

    Returns:
        How many days each dataset ended up with, and how many were described.
    """
    amounts = daily_amounts.publish()
    _say(verbose, f"{len(amounts)} days in {daily_amounts.DEFAULT_PATH}")

    tx_sizes = daily_tx_size.publish()
    _say(verbose, f"{len(tx_sizes)} days in {daily_tx_size.DEFAULT_PATH}")

    fees = daily_fees.publish()
    _say(verbose, f"{len(fees)} days in {daily_fees.DEFAULT_PATH}")

    coins = daily_coins.publish()
    _say(verbose, f"{len(coins)} days in {daily_coins.DEFAULT_PATH}")

    addresses = daily_addresses.publish()
    _say(verbose, f"{len(addresses)} days in {daily_addresses.DEFAULT_PATH}")

    prices = daily_price.update()
    _say(verbose, f"{len(prices)} days in {daily_price.DEFAULT_PATH}")

    forecasts = daily_range_forecast.publish()
    _say(verbose, f"{len(forecasts)} days in {daily_range_forecast.DEFAULT_PATH}")

    second = daily_range_forecast_2.publish()
    _say(verbose, f"{len(second)} days in {daily_range_forecast_2.DEFAULT_PATH}")

    catalogue = catalog.publish(
        written=datetime.now(timezone.utc) if written is None else written
    )
    _say(verbose, f"{len(catalogue['datasets'])} datasets described in {catalog.DEFAULT_PATH}")

    catalog_page.publish(catalogue=catalogue)
    _say(verbose, f"the catalogue stated as a page in {catalog_page.CATALOG_PAGE}")

    return Datasets(
        amount_days=len(amounts),
        tx_size_days=len(tx_sizes),
        fee_days=len(fees),
        coin_days=len(coins),
        address_days=len(addresses),
        price_days=len(prices),
        forecast_days=len(forecasts),
        second_forecast_days=len(second),
        catalogued=len(catalogue["datasets"]),
    )


def _say(verbose: bool, message: str) -> None:
    if verbose:
        print(message, flush=True)
