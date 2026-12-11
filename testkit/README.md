# BTC_pulse test kit

Synthetic, self-checking tests for the blockchain → SQLite → JSON pipeline.
Everything runs offline: no real node, no real blockchain, no SSD access. The
two checks that need a node get the fake one in this directory, on a loopback
port.
Expected results are computed **independently** of crawl and of the SQLite code
(`blockgen.expected_results` walks the chain from the raw blk files itself).

## Quick start

```bash
bash testkit/run_all.sh crawler/build/crawl statistics/src/data/query.py statistics/src/data/verify_day.py
```

The `datagen` package is always checked. The second and third arguments are
optional: give them to check `query.py` and `verify_day.py` against the same
expectations as well, and leave them out once they are gone. Both are marked
obsolete, so the kit is the last place they are still exercised. Ends with
`ALL CHECKS PASSED` or `SOME CHECKS FAILED`.

The checks import `datagen`, so they run on the interpreter it is installed
into: `.venv/bin/python3` by default, or `$PYTHON` when set.

## What is covered

| Script | What it checks |
|---|---|
| `make_edge_cases.py` + `check_crawl.py` | crawl on: complete file, raw zero padding (Core's real preallocated tail), obfuscated padding, unobfuscated file, random garbage after the last block (must fail), real mainnet blocks 0 and 1 (block hashes equal the RPC hashes; `prev_hash` of block 1 equals genesis) |
| `make_chain.py` + `pipeline_check.py` | load → `chain.db`/main chain → daily amounts → JSON exports, against the independent expectation. Options build the hard cases: `--orphan` (stale block with a 5000 BTC tx), `--duplicate` (same block in two files), `--out-of-order` (parent stored after its children), `--shuffle` (download order), `--midnight` (block at exactly 00:00:00 UTC) |
| `pipeline_check.py --crash-after N` | crash while processing the N-th database in the amounts aggregation, then resume: result must equal a clean run |
| `grow_chain.py` + `pipeline_check.py --keep` | new blocks appended to the newest blk file (after a sync): incremental update must match |
| `guard_check.py` | SSD thermal guard: NVMe sensor discovery on fake `/sys` trees (both kernel layouts, no NVMe), pause/continue thresholds |
| `fake_node.py` + `datagen.node_main_chain` | the main-chain hashes fetched over RPC and written out: the dumped file, read back, must equal the independently computed main chain, orphans excluded |
| `datagen.tx_size_from_files` | the same counts rebuilt from the `.dat` files with no database involved, against the same independent expectation: the orphan must stay out and the doubled block must be counted once |
| `datagen.node_day` | one UTC day summed straight from the node, with no file and no database: both the output total to the satoshi and the band counts, against the same independent expectation |
| `fake_node.py` | fake bitcoind RPC serving a synthetic chain, for the hash dump, the day check and `verify_day.py` |

Run the pipeline tests also with `TZ=Europe/Bucharest` (run_all does): all dates must be UTC
regardless of the machine's clock.

## Status

Last run 2026-12-11 against both implementations and against `verify_day.py`:
**ALL CHECKS PASSED**, and again with the second and third arguments left out,
which is the state the kit will be in once they are deleted.

Each script holds one adapter per implementation, naming the same steps in
each, so the checks themselves do not know which one is running and the same
independent expectation applies to both.

The crawler tests need `crawler/build/crawl`, so build it first
(`cd crawler && make`). Everything else is generated into a temporary directory
and removed afterwards; nothing touches the real databases or block files.

## Two things worth hardening

Neither affects the current scenarios; both are traps for later.

- `blockgen.expected_results` picks the tip with
  `max(connected, key=lambda h: (connected[h], ""))`. The tiebreaker is a
  constant, so two tips of equal height would be separated by dict iteration
  order, and `--shuffle` changes that order. No scenario produces such a tie
  today (the orphan sits at height 20 of a 60-block chain), but a future one
  could, and it would flake rather than fail. A deterministic tiebreak would
  settle it.
- `guard_check.py` assigns `q.time.sleep = ...`, which patches the *global*
  `time` module rather than a local reference. Harmless in a script that exits
  immediately afterwards; it would leak into every later test if this kit is
  ever wrapped in pytest and run in the same process.

## Known limitation (documented, not hidden)

`truncated` (a file cut in the middle of a block) currently exits 0: the parser does
not check `fread` results, so a cut block is parsed as if complete. The case is
kept in the kit with expected exit 0; change `cases.json` / `make_edge_cases.py`
to expect 1 once the parser detects it.

## Moving to datagen

`pipeline_check.py` and `guard_check.py` load the module under test from a path.
The **ADAPTER** block at the top of `pipeline_check.py` maps the pipeline steps to
today's `query.py` functions and constants. When the code moves to `datagen`,
change only the adapter and keep `expected.json` / the scenarios as the reference:
old and new implementations must pass the same checks.

The module is imported with `<module>/../../..` on `sys.path` (for
`from src.data import binance`); adjust in the adapter if the layout changes.

## Files

- `blockgen.py` — shared helpers: block/tx builder, XOR obfuscation like Core 28+, blk reader, independent expectation
- `make_chain.py`, `grow_chain.py`, `make_edge_cases.py` — scenario generators
- `check_crawl.py`, `pipeline_check.py`, `guard_check.py` — checks
- `fake_node.py` — fake RPC node
- `run_all.sh` — runs everything
