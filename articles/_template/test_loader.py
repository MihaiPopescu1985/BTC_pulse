"""The loader block's own tests, which need no results to run.

`test_analysis.py` beside this file skips itself until an analysis has been
run, because everything in it reads `results.json`. The loader is different:
it is the part of this template every article copies, and the part that decides
which days a figure is allowed to rest on. It is pure, so it can be checked on
rows made up here, and it is checked unconditionally -- a guard that only runs
once somebody has published is a guard that was missing when it mattered.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def analysis():
    spec = importlib.util.spec_from_file_location(
        f"loader_{HERE.name.replace('-', '_')}", HERE / "analysis.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def rows():
    return [
        {"timestamp": "2026-01-01", "close": 1.0},
        {"timestamp": "2026-01-02", "close": 2.0},
        {"timestamp": "2026-01-03", "close": 3.0},
    ]


def test_until_keeps_the_days_up_to_the_one_asked_for(analysis, rows):
    kept = analysis.until(rows, "2026-01-02")
    assert [row["timestamp"] for row in kept] == ["2026-01-01", "2026-01-02"]


def test_until_refuses_a_day_the_data_has_not_finished(analysis, rows):
    """A figure may not rest on a day that is still being written.

    The datasets warn that their final day may be in progress, the viewer will
    not plot it and the catalogue will not nominate it as notable. An analysis
    was the one place with no such guard: spike 10.7 found an article whose
    last observation was a day the data had not moved past, whose close and
    volume both changed afterwards.
    """
    with pytest.raises(analysis.DataProblem, match="may still be in progress"):
        analysis.until(rows, "2026-01-03")


def test_until_still_tells_its_three_refusals_apart(analysis, rows):
    with pytest.raises(analysis.DataProblem, match="is not in the data"):
        analysis.until(rows, "2026-01-09")
    with pytest.raises(analysis.DataProblem, match="no rows at or before"):
        analysis.until(rows, "2025-12-31")
