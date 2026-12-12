"""Where this layer reads from and writes to.

One place for the paths, so a runner and the viewer cannot disagree about where
a file lives. The published datasets are read here and never written: they
belong to the generator.
"""

from __future__ import annotations

from pathlib import Path


SRC_DIR = Path(__file__).resolve().parent
STATISTICS_DIR = SRC_DIR.parent
REPO_ROOT = STATISTICS_DIR.parent

DATASETS_DIR = REPO_ROOT / "datasets"

OUT_DIR = STATISTICS_DIR / "out"

DEFAULT_PRICE_JSON_PATH = DATASETS_DIR / "daily_price.json"
DEFAULT_AMOUNTS_JSON_PATH = DATASETS_DIR / "daily_amounts.json"
DEFAULT_TX_SIZE_JSON_PATH = DATASETS_DIR / "daily_tx_size.json"

DEFAULT_FEATURES_CSV_PATH = OUT_DIR / "features.csv"
DEFAULT_ONCHAIN_FEATURES_CSV_PATH = OUT_DIR / "onchain_features.csv"
