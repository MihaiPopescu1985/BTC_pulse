"""Shared test fixtures for datagen.

Tests here run without a Bitcoin node, without the SQLite databases and without
network access. Anything that needs one of those is either given a temporary
file built by the test itself, or is not tested here.
"""
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    """Directory holding small, hand-written sample datasets."""
    return FIXTURES_DIR


@pytest.fixture
def write_json(tmp_path: Path):
    """Write a payload to a temporary JSON file and return its path.

    Takes the payload as text, not as an object, so a test can hand over
    malformed JSON on purpose.
    """
    def _write(name: str, text: str) -> Path:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return _write
