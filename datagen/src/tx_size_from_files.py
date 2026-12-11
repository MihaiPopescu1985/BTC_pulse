"""Rebuild the daily transaction-size counts from the block files themselves.

The published dataset is aggregated in SQL out of the databases. This works the
same numbers out a second time by a different route: the crawler is asked for
one row per block -- its hash, its UTC day, and how many of its transactions
fall into each value band -- and those rows are added up here, in Python,
against the node's own list of main-chain hashes. No database takes part. The
two routes therefore share the crawler and nothing else, so a number they agree
on was arrived at twice.

Every main-chain block is counted exactly once. A block that is not on the main
chain lost a race and is passed over, and a block written into two files is
counted under the first copy reached. Main-chain blocks that no file holds are
reported rather than ignored: near the tip that means the hash list is newer
than the files, and anywhere else it means something is missing.

A row says how many of a block's transactions fall in each band, not which, so
what this counts is appearances rather than distinct transactions. Two
transactions in the whole chain appear in two blocks each, and are counted
twice here while the databases hold them once.

Each file's rows are kept, keyed by the file's size. An interrupted run resumes
where it stopped, and a later run asks the crawler only about files that are new
or have grown. A finished block file never changes again; the newest one grows
while the node is syncing, which is what the size catches.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Iterable, NamedTuple, Sequence

from datagen import block_files, daily_tx_size, node_main_chain, paths, thermal_guard
from datagen import validation

# What the crawler is asked for, and the two columns it puts before the counts.
CRAWLER_MODE = "stats"
CRAWLER_COLUMNS = ("block_hash", "date")

# Bumped when the shape of a kept row changes, so older entries are re-read from
# the crawler instead of being misread.
CACHE_FORMAT = 1

BLOCK_HASH = 0
BLOCK_DAY = 1
FIRST_COUNT = 2


class Counts(NamedTuple):
    """What the rows added up to, and what was left out of the total."""

    days: dict[str, list[int]]
    blocks: int
    chain: int
    counted: int
    stale: int
    repeated: int
    missing: list[int]


class Rebuild(NamedTuple):
    """What a completed rebuild wrote, and how it got there."""

    path: Path
    counts: Counts
    files: int
    crawled: int
    seconds: float

    @property
    def days(self) -> int:
        return len(self.counts.days)


def count(
    rows_by_file: Iterable[Iterable[Sequence[Any]]], main_chain: Sequence[str]
) -> Counts:
    """Add up per-block rows into per-day totals, main-chain blocks only.

    ``rows_by_file`` is iterated once and may be a generator, so a rebuild never
    holds more than one file's rows at a time.
    """
    on_chain = set(main_chain)
    counted: set[str] = set()
    days: dict[str, list[int]] = {}
    width = len(daily_tx_size.BUCKET_LABELS)
    blocks = stale = repeated = 0

    for rows in rows_by_file:
        for row in rows:
            blocks += 1
            block_hash = row[BLOCK_HASH]
            if block_hash not in on_chain:
                stale += 1
                continue
            if block_hash in counted:
                repeated += 1
                continue
            counted.add(block_hash)
            total = days.setdefault(row[BLOCK_DAY], [0] * width)
            for index, value in enumerate(row[FIRST_COUNT:]):
                total[index] += value

    return Counts(
        days={day: days[day] for day in sorted(days)},
        blocks=blocks,
        chain=len(main_chain),
        counted=len(counted),
        stale=stale,
        repeated=repeated,
        missing=[
            height
            for height, block_hash in enumerate(main_chain)
            if block_hash not in counted
        ],
    )


def block_rows(dat_file: Path, *, crawler: str | Path | None = None) -> list[list[Any]]:
    """Ask the crawler for one row per block in ``dat_file``.

    Raises:
        FileNotFoundError: the crawler is not where it is expected.
        RuntimeError: the crawler failed, or printed something unusable.
        ValueError: a row is not a block hash, a day and a count per band.
    """
    binary = Path(crawler) if crawler is not None else paths.crawl_binary()
    if not binary.is_file():
        raise FileNotFoundError(
            f"the crawler is not at {binary}. Build it, or set "
            f"{paths.DATABASE_DIR_VARIABLE} to where it is."
        )

    finished = subprocess.run(
        [str(binary), str(dat_file), CRAWLER_MODE], capture_output=True
    )
    if finished.returncode != 0:
        raise RuntimeError(
            f"the crawler failed on {dat_file} (exit {finished.returncode}): "
            f"{finished.stderr.decode('utf-8', 'replace').strip() or '(no output)'}"
        )
    try:
        payload = json.loads(finished.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            f"the crawler printed something that is not JSON for {dat_file}. It "
            f"has to be built with the per-block counts backend for this: "
            f"{finished.stdout[:200]!r}"
        ) from error

    return _rows_from(payload, where=str(dat_file))


def cached_block_rows(
    dat_file: Path,
    *,
    cache_dir: str | Path | None = None,
    refresh: bool = False,
    crawler: str | Path | None = None,
) -> tuple[list[list[Any]], bool]:
    """The file's rows, and whether the crawler had to be asked for them.

    A kept copy is used when it was made from a file of the same size, which is
    what tells a finished block file apart from one the node is still writing.
    """
    directory = Path(cache_dir) if cache_dir is not None else paths.block_stats_cache()
    directory.mkdir(parents=True, exist_ok=True)
    entry = directory / f"{dat_file.name}.json"
    size = dat_file.stat().st_size

    if not refresh:
        kept = _kept_rows(entry, size)
        if kept is not None:
            return kept, False

    rows = block_rows(dat_file, crawler=crawler)
    validation.write_json_file(
        entry, {"format": CACHE_FORMAT, "size": size, "rows": rows}, indent=None
    )
    return rows, True


def rebuild(
    *,
    path: str | Path | None = None,
    hashes: str | Path | None = None,
    pattern: str = block_files.BLOCK_FILE_PATTERN,
    limit: int = 0,
    cache_dir: str | Path | None = None,
    refresh: bool = False,
    crawler: str | Path | None = None,
    verbose: bool = True,
) -> Rebuild:
    """Rebuild the counts from the block files and write them out.

    ``path`` defaults to a file beside the databases rather than to the
    published dataset: this is something to compare that against, and
    overwriting it is a thing to ask for rather than to get by default.

    Raises:
        FileNotFoundError: no block files, no crawler, or no hash list.
        RuntimeError: the crawler failed on a file.
        ValueError: the crawler's bands and the published bands disagree.
    """
    paths.require_dir(paths.blocks_dir(), variable=paths.BLOCKS_DIR_VARIABLE)
    target = Path(path) if path is not None else paths.tx_size_from_files_json()
    main_chain = node_main_chain.load(hashes)

    dat_files = sorted(paths.blocks_dir().glob(pattern))
    if limit > 0:
        dat_files = dat_files[:limit]
    if not dat_files:
        raise FileNotFoundError(
            f"no files matching '{pattern}' in {paths.blocks_dir()}. There is "
            f"nothing to rebuild from."
        )

    started = time.monotonic()
    crawled = 0

    def rows_of_each() -> Iterable[list[list[Any]]]:
        nonlocal crawled
        for number, dat_file in enumerate(dat_files, start=1):
            thermal_guard.wait_until_cool(verbose=verbose)
            rows, asked = cached_block_rows(
                dat_file, cache_dir=cache_dir, refresh=refresh, crawler=crawler
            )
            if asked:
                crawled += 1
                if verbose:
                    print(
                        f"  {number}/{len(dat_files)} {dat_file.name}: "
                        f"{len(rows)} blocks",
                        flush=True,
                    )
            yield rows

    if verbose:
        print(
            f"Rebuilding from {len(dat_files)} block files in {paths.blocks_dir()}, "
            f"against {len(main_chain)} main-chain hashes",
            flush=True,
        )
    counts = count(rows_of_each(), main_chain)
    daily_tx_size.write(counts.days, target)

    result = Rebuild(
        path=target,
        counts=counts,
        files=len(dat_files),
        crawled=crawled,
        seconds=time.monotonic() - started,
    )
    if verbose:
        print(describe(result), flush=True)
    return result


def describe(result: Rebuild) -> str:
    """The rebuild as a short report, including what was left out and why."""
    counts = result.counts
    lines = [
        f"Blocks found in the files : {counts.blocks}",
        f"Counted on the main chain : {counts.counted} of {counts.chain}",
        f"Skipped, not on the chain : {counts.stale}",
        f"Skipped, already counted  : {counts.repeated}",
    ]
    if counts.missing:
        heads = ", ".join(str(height) for height in counts.missing[:10])
        more = f" (+{len(counts.missing) - 10} more)" if len(counts.missing) > 10 else ""
        lines.append(
            f"WARNING: {len(counts.missing)} main-chain blocks are in no file.\n"
            f"         Heights: {heads}{more}\n"
            f"         At the top of the chain that means the hash list is newer\n"
            f"         than the files; anywhere else it needs looking into."
        )
    lines.append(
        f"Wrote {result.days} days to {result.path} in {result.seconds:.1f}s "
        f"({result.crawled} of {result.files} files read by the crawler)"
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the rebuild from the command line, and return the exit status."""
    parser = argparse.ArgumentParser(
        prog="python -m datagen.tx_size_from_files",
        description=__doc__.splitlines()[0],
    )
    parser.add_argument(
        "-o", "--out", help="where to write; beside the databases by default"
    )
    parser.add_argument("--hashes", help="the main-chain hash list to count against")
    parser.add_argument("--cache", help="where to keep the crawler's output")
    parser.add_argument(
        "--refresh", action="store_true", help="read every file again, ignoring the cache"
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="only the first N block files"
    )
    parser.add_argument(
        "--pattern", default=block_files.BLOCK_FILE_PATTERN, help="which files to read"
    )
    parser.add_argument("--crawl", help="the crawler binary")
    parser.add_argument("-q", "--quiet", action="store_true", help="no progress output")
    arguments = parser.parse_args(argv)

    try:
        rebuild(
            path=arguments.out,
            hashes=arguments.hashes,
            pattern=arguments.pattern,
            limit=arguments.limit,
            cache_dir=arguments.cache,
            refresh=arguments.refresh,
            crawler=arguments.crawl,
            verbose=not arguments.quiet,
        )
    except (OSError, RuntimeError, ValueError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0


def _rows_from(payload: Any, *, where: str) -> list[list[Any]]:
    """Check the crawler's output and hand back its rows."""
    expected = (*CRAWLER_COLUMNS, *daily_tx_size.BUCKET_LABELS)
    if not isinstance(payload, list) or not payload:
        raise RuntimeError(
            f"the crawler printed no rows for {where}, not even a header row."
        )
    header = payload[0]
    if not isinstance(header, list) or tuple(header) != expected:
        raise ValueError(
            f"the crawler's columns for {where} are {header!r} and the bands "
            f"published here are {list(expected)}. The two have to agree, or the "
            f"counts would be filed under the wrong bands."
        )
    return [
        _validated_row(row, where=f"{where} row {number}")
        for number, row in enumerate(payload[1:], start=1)
    ]


def _validated_row(row: Any, *, where: str) -> list[Any]:
    """One block's row: its hash, its day, and a count per band."""
    width = len(daily_tx_size.BUCKET_LABELS) + FIRST_COUNT
    if not isinstance(row, list) or len(row) != width:
        raise ValueError(
            f"{where} must hold {width} values (a hash, a day and "
            f"{len(daily_tx_size.BUCKET_LABELS)} counts); got {row!r}."
        )
    return [
        validation.as_block_hash(row[BLOCK_HASH], where=f"{where} block hash"),
        validation.validate_day(row[BLOCK_DAY], where=where, field="date"),
        *(
            validation.as_non_negative_count(value, where=f"{where} band '{label}'")
            for label, value in zip(daily_tx_size.BUCKET_LABELS, row[FIRST_COUNT:])
        ),
    ]


def _kept_rows(entry: Path, size: int) -> list[list[Any]] | None:
    """Rows kept from an earlier run, if they were made from a file this size.

    Anything unreadable, outdated or malformed counts as nothing kept: the cache
    is worked out from the block files, so it can always be made again.
    """
    try:
        payload = json.loads(entry.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("format") != CACHE_FORMAT or payload.get("size") != size:
        return None
    rows = payload.get("rows")
    if not isinstance(rows, list):
        return None
    try:
        return [
            _validated_row(row, where=f"{entry} row {number}")
            for number, row in enumerate(rows, start=1)
        ]
    except ValueError:
        return None


if __name__ == "__main__":
    sys.exit(main())
