"""Where the published datasets live.

The datasets sit in ``datasets/`` at the workspace root, beside the subprojects
rather than inside one of them, because they are the interface between layers
and this layer writes them.

The databases are a different matter, and the asymmetry is deliberate: they are
hundreds of gigabytes on a drive of their own, so their location is machine
configuration rather than a layout decision.
"""
from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
REPO_ROOT = PROJECT_DIR.parent

DATASETS_DIR = REPO_ROOT / "datasets"

# The one file this package writes that is not data. The catalogue describes
# data that moves hourly, so the page stating it has to be rewritten hourly
# too, and the thing that writes the data is the only thing that knows when
# that happened. Its address is published -- the site's nav, llms.txt and the
# retired site's redirects all name it -- so the page is written where it is
# already read from rather than moved somewhere more convenient.
VIEWER_DIR = REPO_ROOT / "viewer"
CATALOG_PAGE = VIEWER_DIR / "catalog.html"

# The page the site header is taken from, so that it is shared rather than
# copied into a sixth place.
HEADER_SOURCE = VIEWER_DIR / "index.html"

DAILY_PRICE_JSON = DATASETS_DIR / "daily_price.json"
DAILY_AMOUNTS_JSON = DATASETS_DIR / "daily_amounts.json"
DAILY_TX_SIZE_JSON = DATASETS_DIR / "daily_tx_size.json"
DAILY_FEES_JSON = DATASETS_DIR / "daily_fees.json"
DAILY_COINS_JSON = DATASETS_DIR / "daily_coins.json"
DAILY_ADDRESSES_JSON = DATASETS_DIR / "daily_addresses.json"
DAILY_RANGE_FORECAST_JSON = DATASETS_DIR / "daily_range_forecast.json"
DAILY_RANGE_FORECAST_2_JSON = DATASETS_DIR / "daily_range_forecast_2.json"

# The node writes blk*.dat continuously, on a large spinning disk; the databases
# are written once and then only read, on an SSD. Both are mount points, so they
# are configuration rather than layout, and the defaults are this machine's.
BLOCKS_DIR_VARIABLE = "DATAGEN_BLOCKS_DIR"
DATABASE_DIR_VARIABLE = "DATAGEN_DATABASE_DIR"

DEFAULT_BLOCKS_DIR = Path("/media/mihai/Expansion/bitcoin-data/blocks")
DEFAULT_DATABASE_DIR = Path("/media/mihai/BTC/databases")

# Read on call, not at import: the environment is then free to change, and a
# test can point these somewhere else without reloading the module.


def blocks_dir() -> Path:
    """Directory holding the node's ``blk*.dat`` files."""
    return Path(os.environ.get(BLOCKS_DIR_VARIABLE) or DEFAULT_BLOCKS_DIR)


def database_dir() -> Path:
    """Directory holding the generated databases and the crawl binary."""
    return Path(os.environ.get(DATABASE_DIR_VARIABLE) or DEFAULT_DATABASE_DIR)


def crawl_binary() -> Path:
    """The compiled crawler that turns a ``blk*.dat`` file into a database."""
    return database_dir() / "crawl"


def amounts_db() -> Path:
    """Database of per-day output totals."""
    return database_dir() / "btc_amounts.db"


def tx_size_db() -> Path:
    """Database of per-day transaction counts by value band."""
    return database_dir() / "btc_tx_size.db"


def fees_db() -> Path:
    """Database of per-day fees and fee rates."""
    return database_dir() / "btc_fees.db"


def coins_db() -> Path:
    """Database of the coins created and spent per day."""
    return database_dir() / "btc_coins.db"


def coin_age_db() -> Path:
    """Database of the bitcoin spent per day, by the day it was created."""
    return database_dir() / "btc_coin_age.db"


def balances_db() -> Path:
    """Database of how many addresses hold how much, per day."""
    return database_dir() / "btc_balances.db"


def balances_dir() -> Path:
    """What every address held some days ago, for the next run to go on from."""
    return database_dir() / "btc_balances"


def chain_db() -> Path:
    """Database of block headers and the resolved main chain."""
    return database_dir() / "chain.db"


def main_chain_hashes() -> Path:
    """The node's main-chain block hashes, one per line, the line being the height."""
    return database_dir() / "main_chain_hashes.txt"


def block_stats_cache() -> Path:
    """Where the crawler's per-block counts are kept between rebuilds."""
    return database_dir() / "block_stats_cache"


def tx_size_from_files_json() -> Path:
    """The transaction counts rebuilt from the block files.

    Beside the databases rather than in ``datasets/``: it is something to
    compare the published dataset against, not a second published copy of it.
    """
    return database_dir() / "daily_tx_size_from_files.json"


def require_dir(path: Path, *, variable: str) -> Path:
    """Return ``path``, or raise if it is not a directory that exists.

    Both configured directories are external mounts, so "missing" usually means
    "not mounted" rather than "misconfigured". The message names the variable
    either way, so it is clear what to point elsewhere.
    """
    if not path.is_dir():
        raise FileNotFoundError(
            f"{path} is not a directory. Set {variable} to the right location, "
            f"or mount the drive it is on."
        )
    return path
