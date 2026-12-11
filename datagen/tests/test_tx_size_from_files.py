"""Tests for rebuilding the transaction-size counts from the block files.

No real crawler and no real block files take part. A stand-in crawler prints
whatever rows a test gives it, so what is checked is the aggregation: which
blocks are counted, which are left out, and what is reported about both.
"""
from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from datagen import daily_tx_size, paths, thermal_guard, tx_size_from_files

BANDS = len(daily_tx_size.BUCKET_LABELS)


def hash_of(height: int) -> str:
    return f"{height:064x}"


def row(height: int, day: str, *, band: int = 4, transactions: int = 1) -> list:
    """One block's row as the crawler prints it."""
    counts = [0] * BANDS
    counts[band] = transactions
    return [hash_of(height), day, *counts]


def crawler_output(rows: list[list]) -> str:
    header = [*tx_size_from_files.CRAWLER_COLUMNS, *daily_tx_size.BUCKET_LABELS]
    return json.dumps([header, *rows])


@pytest.fixture
def crawler(temporary_database_dir):
    """A stand-in crawler, at the location the package expects it.

    ``answer(file, rows=...)`` says what it prints for one block file;
    ``answer(file, out=..., err=..., code=...)`` makes it misbehave on purpose,
    and ``calls`` records what it was asked about.
    """
    directory = temporary_database_dir
    answers_file = directory / "answers.json"
    calls_file = directory / "calls.txt"
    answers_file.write_text("{}")
    calls_file.write_text("")

    binary = paths.crawl_binary()
    binary.write_text(
        f"""#!{sys.executable}
import json, pathlib, sys
answers = json.loads(pathlib.Path({str(answers_file)!r}).read_text())
with open({str(calls_file)!r}, "a") as record:
    record.write(" ".join(sys.argv[1:]) + "\\n")
entry = answers.get(pathlib.Path(sys.argv[1]).name, {{"out": "", "err": "", "code": 0}})
sys.stdout.write(entry.get("out", ""))
sys.stderr.write(entry.get("err", ""))
sys.exit(entry.get("code", 0))
"""
    )
    binary.chmod(binary.stat().st_mode | stat.S_IXUSR)

    class Crawler:
        path = binary

        def answer(self, name, *, rows=None, out=None, err="", code=0):
            answers = json.loads(answers_file.read_text())
            answers[name] = {
                "out": crawler_output(rows) if rows is not None else (out or ""),
                "err": err,
                "code": code,
            }
            answers_file.write_text(json.dumps(answers))

        @property
        def calls(self):
            return [line for line in calls_file.read_text().splitlines() if line]

    return Crawler()


@pytest.fixture
def blocks(monkeypatch, tmp_path):
    """A block files directory, with a helper to put a file in it."""
    directory = tmp_path / "blocks"
    directory.mkdir()
    monkeypatch.setenv(paths.BLOCKS_DIR_VARIABLE, str(directory))

    def _add(name: str, size: int = 1024) -> Path:
        path = directory / name
        path.write_bytes(b"\0" * size)
        return path

    _add.dir = directory
    return _add


@pytest.fixture
def hash_list(tmp_path):
    """A main-chain hash list, written by height."""
    def _write(heights) -> Path:
        path = tmp_path / "hashes.txt"
        path.write_text("".join(f"{hash_of(height)}\n" for height in heights))
        return path

    return _write


# --- adding the rows up -----------------------------------------------------


def test_a_block_is_counted_on_its_own_day():
    counts = tx_size_from_files.count([[row(0, "2009-01-03")]], [hash_of(0)])

    assert counts.days == {"2009-01-03": [0, 0, 0, 0, 1, 0, 0, 0]}
    assert counts.counted == 1
    assert counts.blocks == 1


def test_blocks_of_the_same_day_add_up():
    rows = [row(0, "2009-01-03", transactions=2), row(1, "2009-01-03", transactions=3)]

    counts = tx_size_from_files.count([rows], [hash_of(0), hash_of(1)])

    assert counts.days["2009-01-03"][4] == 5


def test_each_band_keeps_its_own_column():
    rows = [row(0, "2009-01-03", band=0), row(1, "2009-01-03", band=7)]

    counts = tx_size_from_files.count([rows], [hash_of(0), hash_of(1)])

    assert counts.days["2009-01-03"] == [1, 0, 0, 0, 0, 0, 0, 1]


def test_a_block_that_is_not_on_the_chain_is_left_out():
    """It lost a race, so its transactions never happened as far as this goes."""
    rows = [row(0, "2009-01-03"), row(99, "2009-01-03", transactions=5000)]

    counts = tx_size_from_files.count([rows], [hash_of(0)])

    assert counts.days["2009-01-03"][4] == 1
    assert counts.stale == 1
    assert counts.counted == 1


def test_the_same_block_in_two_files_is_counted_once():
    counts = tx_size_from_files.count(
        [[row(0, "2009-01-03")], [row(0, "2009-01-03")]], [hash_of(0)]
    )

    assert counts.days["2009-01-03"][4] == 1
    assert counts.repeated == 1
    assert counts.blocks == 2


def test_a_main_chain_block_in_no_file_is_reported_by_height():
    counts = tx_size_from_files.count(
        [[row(0, "2009-01-03"), row(2, "2009-01-04")]],
        [hash_of(0), hash_of(1), hash_of(2)],
    )

    assert counts.missing == [1]
    assert counts.counted == 2
    assert counts.chain == 3


def test_days_come_out_in_order():
    rows = [row(0, "2009-01-05"), row(1, "2009-01-03"), row(2, "2009-01-04")]

    counts = tx_size_from_files.count([rows], [hash_of(h) for h in range(3)])

    assert list(counts.days) == ["2009-01-03", "2009-01-04", "2009-01-05"]


def test_nothing_at_all_is_no_days():
    counts = tx_size_from_files.count([], [])

    assert counts == tx_size_from_files.Counts(
        days={}, blocks=0, chain=0, counted=0, stale=0, repeated=0, missing=[]
    )


def test_the_files_are_walked_once_and_lazily():
    """A rebuild must never hold more than one file's rows at a time."""
    def one_file_at_a_time():
        yield [row(0, "2009-01-03")]
        yield [row(1, "2009-01-04")]

    counts = tx_size_from_files.count(
        one_file_at_a_time(), [hash_of(0), hash_of(1)]
    )

    assert counts.counted == 2


def test_a_day_of_zeros_is_still_a_day():
    counts = tx_size_from_files.count(
        [[row(0, "2009-01-03", transactions=0)]], [hash_of(0)]
    )

    assert counts.days == {"2009-01-03": [0] * BANDS}


# --- asking the crawler -----------------------------------------------------


def test_the_crawler_is_asked_for_per_block_counts(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])

    rows = tx_size_from_files.block_rows(dat_file)

    assert rows == [row(0, "2009-01-03")]
    assert crawler.calls == [f"{dat_file} {tx_size_from_files.CRAWLER_MODE}"]


def test_columns_that_are_not_the_published_bands_are_refused(crawler, blocks):
    """The crawler's labels and the bands here have to be the same labels."""
    dat_file = blocks("blk00000.dat")
    crawler.answer(
        dat_file.name,
        out=json.dumps([["block_hash", "date", "0-1 BTC"], [hash_of(0), "2009-01-03", 1]]),
    )

    with pytest.raises(ValueError, match="have to agree"):
        tx_size_from_files.block_rows(dat_file)


def test_a_crawler_that_fails_reports_what_it_said(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, out="", err="bad magic number", code=2)

    with pytest.raises(RuntimeError, match="exit 2.*bad magic number"):
        tx_size_from_files.block_rows(dat_file)


def test_output_that_is_not_json_names_the_backend(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, out="INSERT INTO block VALUES (1);")

    with pytest.raises(RuntimeError, match="per-block counts backend"):
        tx_size_from_files.block_rows(dat_file)


def test_no_rows_at_all_is_refused(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, out="[]")

    with pytest.raises(RuntimeError, match="not even a header"):
        tx_size_from_files.block_rows(dat_file)


def test_a_row_of_the_wrong_width_is_refused(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[[hash_of(0), "2009-01-03", 1]])

    with pytest.raises(ValueError, match="must hold 10 values"):
        tx_size_from_files.block_rows(dat_file)


def test_a_row_without_a_block_hash_is_refused(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[["not-a-hash", "2009-01-03", *([0] * BANDS)]])

    with pytest.raises(ValueError, match="block hash"):
        tx_size_from_files.block_rows(dat_file)


def test_a_row_without_a_proper_day_is_refused(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[[hash_of(0), "2009-1-3", *([0] * BANDS)]])

    with pytest.raises(ValueError, match="%Y-%m-%d"):
        tx_size_from_files.block_rows(dat_file)


def test_a_negative_count_is_refused(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    counts = [0] * BANDS
    counts[2] = -1
    crawler.answer(dat_file.name, rows=[[hash_of(0), "2009-01-03", *counts]])

    with pytest.raises(ValueError, match="greater than or equal to 0"):
        tx_size_from_files.block_rows(dat_file)


def test_a_missing_crawler_names_the_variable(temporary_database_dir, blocks):
    dat_file = blocks("blk00000.dat")

    with pytest.raises(FileNotFoundError, match=paths.DATABASE_DIR_VARIABLE):
        tx_size_from_files.block_rows(dat_file)


def test_another_crawler_can_be_given(crawler, blocks, tmp_path):
    dat_file = blocks("blk00000.dat")

    with pytest.raises(FileNotFoundError, match="elsewhere"):
        tx_size_from_files.block_rows(dat_file, crawler=tmp_path / "elsewhere")


# --- keeping what the crawler said ------------------------------------------


def test_the_crawler_is_asked_once_for_a_file_that_has_not_changed(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])

    first, asked_first = tx_size_from_files.cached_block_rows(dat_file)
    second, asked_second = tx_size_from_files.cached_block_rows(dat_file)

    assert first == second
    assert (asked_first, asked_second) == (True, False)
    assert len(crawler.calls) == 1


def test_a_file_that_grew_is_read_again(crawler, blocks):
    """The newest block file grows while the node is syncing."""
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])
    tx_size_from_files.cached_block_rows(dat_file)

    dat_file.write_bytes(b"\0" * 2048)
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03"), row(1, "2009-01-04")])
    rows, asked = tx_size_from_files.cached_block_rows(dat_file)

    assert asked is True
    assert len(rows) == 2


def test_a_file_that_shrank_is_read_again(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])
    tx_size_from_files.cached_block_rows(dat_file)

    dat_file.write_bytes(b"\0" * 16)
    _, asked = tx_size_from_files.cached_block_rows(dat_file)

    assert asked is True


def test_a_refresh_ignores_what_was_kept(crawler, blocks):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])
    tx_size_from_files.cached_block_rows(dat_file)

    _, asked = tx_size_from_files.cached_block_rows(dat_file, refresh=True)

    assert asked is True
    assert len(crawler.calls) == 2


def test_an_entry_in_an_older_format_is_ignored(crawler, blocks, tmp_path):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / f"{dat_file.name}.json").write_text(
        json.dumps({"format": 0, "size": dat_file.stat().st_size, "rows": []})
    )

    _, asked = tx_size_from_files.cached_block_rows(dat_file, cache_dir=cache)

    assert asked is True


def test_an_unreadable_entry_is_ignored(crawler, blocks, tmp_path):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / f"{dat_file.name}.json").write_text("{ truncated")

    rows, asked = tx_size_from_files.cached_block_rows(dat_file, cache_dir=cache)

    assert asked is True
    assert rows == [row(0, "2009-01-03")]


def test_an_entry_holding_a_bad_row_is_ignored(crawler, blocks, tmp_path):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / f"{dat_file.name}.json").write_text(
        json.dumps(
            {
                "format": tx_size_from_files.CACHE_FORMAT,
                "size": dat_file.stat().st_size,
                "rows": [["nonsense"]],
            }
        )
    )

    _, asked = tx_size_from_files.cached_block_rows(dat_file, cache_dir=cache)

    assert asked is True


def test_what_was_kept_is_where_it_was_asked_for(crawler, blocks, tmp_path):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])
    cache = tmp_path / "elsewhere"

    tx_size_from_files.cached_block_rows(dat_file, cache_dir=cache)

    assert (cache / f"{dat_file.name}.json").is_file()


def test_the_default_cache_sits_beside_the_databases(
    crawler, blocks, temporary_database_dir
):
    dat_file = blocks("blk00000.dat")
    crawler.answer(dat_file.name, rows=[row(0, "2009-01-03")])

    tx_size_from_files.cached_block_rows(dat_file)

    assert (paths.block_stats_cache() / f"{dat_file.name}.json").is_file()
    assert paths.block_stats_cache().parent == temporary_database_dir


# --- the whole rebuild ------------------------------------------------------


@pytest.fixture
def three_files(crawler, blocks, hash_list):
    """Three block files holding heights 0..3, with height 2 stale and doubled."""
    for name, rows in (
        ("blk00000.dat", [row(0, "2009-01-03"), row(1, "2009-01-03")]),
        ("blk00001.dat", [row(2, "2009-01-04"), row(99, "2009-01-04")]),
        ("blk00002.dat", [row(2, "2009-01-04"), row(3, "2009-01-05")]),
    ):
        dat_file = blocks(name)
        crawler.answer(dat_file.name, rows=rows)
    return hash_list(range(4))


def test_the_rebuild_writes_the_dataset(three_files, tmp_path):
    target = tmp_path / "rebuilt.json"

    tx_size_from_files.rebuild(path=target, hashes=three_files, verbose=False)

    assert daily_tx_size.load_buckets(target) == {
        "2009-01-03": [0, 0, 0, 0, 2, 0, 0, 0],
        "2009-01-04": [0, 0, 0, 0, 1, 0, 0, 0],
        "2009-01-05": [0, 0, 0, 0, 1, 0, 0, 0],
    }


def test_the_rebuild_reports_what_it_did(three_files, tmp_path):
    result = tx_size_from_files.rebuild(
        path=tmp_path / "rebuilt.json", hashes=three_files, verbose=False
    )

    assert result.files == 3
    assert result.crawled == 3
    assert result.days == 3
    assert result.counts.blocks == 6
    assert result.counts.counted == 4
    assert result.counts.stale == 1
    assert result.counts.repeated == 1
    assert result.counts.missing == []


def test_the_rebuild_goes_beside_the_databases_by_default(
    three_files, temporary_database_dir
):
    result = tx_size_from_files.rebuild(hashes=three_files, verbose=False)

    assert result.path == paths.tx_size_from_files_json()
    assert result.path.parent == temporary_database_dir


def test_a_second_run_asks_the_crawler_nothing(three_files, crawler, tmp_path):
    target = tmp_path / "rebuilt.json"
    tx_size_from_files.rebuild(path=target, hashes=three_files, verbose=False)

    result = tx_size_from_files.rebuild(path=target, hashes=three_files, verbose=False)

    assert result.crawled == 0
    assert len(crawler.calls) == 3


def test_only_the_first_files_are_read_when_a_limit_is_given(three_files, tmp_path):
    result = tx_size_from_files.rebuild(
        path=tmp_path / "rebuilt.json", hashes=three_files, limit=1, verbose=False
    )

    assert result.files == 1
    assert result.counts.missing == [2, 3]


def test_a_pattern_chooses_the_files(three_files, tmp_path):
    result = tx_size_from_files.rebuild(
        path=tmp_path / "rebuilt.json",
        hashes=three_files,
        pattern="blk0000[01].dat",
        verbose=False,
    )

    assert result.files == 2


def test_no_block_files_is_nothing_to_rebuild_from(
    crawler, blocks, hash_list, tmp_path
):
    with pytest.raises(FileNotFoundError, match="nothing to rebuild from"):
        tx_size_from_files.rebuild(
            path=tmp_path / "rebuilt.json", hashes=hash_list([0]), verbose=False
        )


def test_no_hash_list_is_refused(three_files, temporary_database_dir, tmp_path):
    with pytest.raises(FileNotFoundError, match="running node"):
        tx_size_from_files.rebuild(
            path=tmp_path / "rebuilt.json",
            hashes=tmp_path / "absent.txt",
            verbose=False,
        )


def test_a_missing_blocks_directory_names_the_variable(
    crawler, monkeypatch, tmp_path, hash_list
):
    monkeypatch.setenv(paths.BLOCKS_DIR_VARIABLE, str(tmp_path / "not-mounted"))

    with pytest.raises(FileNotFoundError, match=paths.BLOCKS_DIR_VARIABLE):
        tx_size_from_files.rebuild(hashes=hash_list([0]), verbose=False)


def test_the_drive_is_let_cool_between_files(three_files, monkeypatch, tmp_path):
    waits = []
    monkeypatch.setattr(
        thermal_guard, "wait_until_cool", lambda **_: waits.append(1)
    )

    tx_size_from_files.rebuild(
        path=tmp_path / "rebuilt.json", hashes=three_files, verbose=False
    )

    assert len(waits) == 3


def test_the_published_dataset_is_only_written_when_asked(
    three_files, temporary_database_dir
):
    """The default must not be to overwrite what the databases published."""
    result = tx_size_from_files.rebuild(hashes=three_files, verbose=False)

    assert result.path != Path(daily_tx_size.DEFAULT_PATH)
    assert result.path.parent == temporary_database_dir


def test_the_run_is_reported_as_it_goes(three_files, tmp_path, capsys):
    tx_size_from_files.rebuild(
        path=tmp_path / "rebuilt.json", hashes=three_files, verbose=True
    )

    printed = capsys.readouterr().out
    assert "blk00000.dat" in printed
    assert "Counted on the main chain : 4 of 4" in printed
    assert "Skipped, not on the chain : 1" in printed


def test_nothing_is_printed_when_quiet(three_files, tmp_path, capsys):
    tx_size_from_files.rebuild(
        path=tmp_path / "rebuilt.json", hashes=three_files, verbose=False
    )

    assert capsys.readouterr().out == ""


# --- the report -------------------------------------------------------------


def report_for(missing) -> str:
    counts = tx_size_from_files.Counts(
        days={"2009-01-03": [0] * BANDS},
        blocks=10,
        chain=5 + len(missing),
        counted=5,
        stale=3,
        repeated=2,
        missing=list(missing),
    )
    return tx_size_from_files.describe(
        tx_size_from_files.Rebuild(
            path=Path("rebuilt.json"), counts=counts, files=2, crawled=1, seconds=0.5
        )
    )


def test_the_report_shows_what_was_left_out():
    report = report_for([])

    assert "Blocks found in the files : 10" in report
    assert "Counted on the main chain : 5 of 5" in report
    assert "Skipped, not on the chain : 3" in report
    assert "Skipped, already counted  : 2" in report
    assert "WARNING" not in report


def test_the_report_warns_about_blocks_no_file_held():
    report = report_for([7, 8])

    assert "WARNING: 2 main-chain blocks are in no file" in report
    assert "Heights: 7, 8" in report


def test_the_report_does_not_list_every_missing_height():
    report = report_for(range(30))

    assert "Heights: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9 (+20 more)" in report


# --- the command line -------------------------------------------------------


def test_the_command_line_rebuilds(three_files, tmp_path):
    target = tmp_path / "rebuilt.json"

    status = tx_size_from_files.main(
        ["--hashes", str(three_files), "--out", str(target), "-q"]
    )

    assert status == 0
    assert len(daily_tx_size.load_buckets(target)) == 3


def test_the_command_line_passes_on_what_it_was_given(three_files, monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(
        tx_size_from_files,
        "rebuild",
        lambda **options: seen.update(options) or _rebuilt(),
    )

    tx_size_from_files.main(
        ["--hashes", str(three_files), "--out", "out.json", "--limit", "2",
         "--refresh", "--pattern", "blk*.dat", "--cache", "cache"]
    )

    assert seen["limit"] == 2
    assert seen["refresh"] is True
    assert seen["path"] == "out.json"
    assert seen["cache_dir"] == "cache"
    assert seen["verbose"] is True


def test_the_command_line_can_be_quiet(three_files, tmp_path, capsys):
    tx_size_from_files.main(
        ["--hashes", str(three_files), "--out", str(tmp_path / "out.json"), "-q"]
    )

    assert capsys.readouterr().out == ""


def test_a_failure_is_reported_and_not_raised(crawler, blocks, tmp_path, capsys):
    """A tool run by hand reports the problem; it does not print a traceback."""
    status = tx_size_from_files.main(
        ["--hashes", str(tmp_path / "absent.txt"), "--out", str(tmp_path / "o.json"), "-q"]
    )

    assert status == 1
    assert "FileNotFoundError" in capsys.readouterr().err


def test_an_unknown_argument_is_refused():
    with pytest.raises(SystemExit) as exit_code:
        tx_size_from_files.main(["--no-such-option"])

    assert exit_code.value.code == 2


def _rebuilt() -> tx_size_from_files.Rebuild:
    counts = tx_size_from_files.Counts(
        days={}, blocks=0, chain=0, counted=0, stale=0, repeated=0, missing=[]
    )
    return tx_size_from_files.Rebuild(
        path=Path("out.json"), counts=counts, files=0, crawled=0, seconds=0.0
    )
