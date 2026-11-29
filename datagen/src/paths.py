"""Where the published datasets live.

This is the generator's side of the contract: the analysis layer asks this
module, never a relative path of its own.

Resolved from this file rather than from the working directory, so a caller can
run from anywhere. That relies on an editable install, which is how datagen is
meant to be installed -- see the README.
"""
from __future__ import annotations

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
REPO_ROOT = PROJECT_DIR.parent

# The datasets still live under statistics/ because query.py, which writes them,
# has not migrated yet. When it does, the files move to PROJECT_DIR / "data"
# (already created and gitignored) and this one line changes with them. Until
# then this is simply where they are, and pointing anywhere else would split the
# truth between a writer and its readers.
DATA_DIR = REPO_ROOT / "statistics" / "data"

DAILY_PRICE_JSON = DATA_DIR / "daily_price.json"
DAILY_AMOUNTS_JSON = DATA_DIR / "daily_amounts.json"
DAILY_TX_SIZE_JSON = DATA_DIR / "daily_tx_size.json"
