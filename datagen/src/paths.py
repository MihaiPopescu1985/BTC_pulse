"""Where the published datasets live.

The datasets sit in ``datasets/`` at the workspace root, beside the subprojects
rather than inside one of them, because they are the interface between layers
and this layer writes them.

The databases are a different matter, and the asymmetry is deliberate: they are
over a terabyte on dedicated external drives, so their location is machine
configuration rather than a layout decision.
"""
from __future__ import annotations

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
REPO_ROOT = PROJECT_DIR.parent

DATASETS_DIR = REPO_ROOT / "datasets"

DAILY_PRICE_JSON = DATASETS_DIR / "daily_price.json"
DAILY_AMOUNTS_JSON = DATASETS_DIR / "daily_amounts.json"
DAILY_TX_SIZE_JSON = DATASETS_DIR / "daily_tx_size.json"
