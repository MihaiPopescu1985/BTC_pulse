# BTC_pulse test kit

Synthetic, self-checking tests for the blockchain → SQLite → JSON pipeline.
Everything runs offline: no real node, no real blockchain, no SSD access. The
two checks that need a node get the fake one in this directory, on a loopback
port.
Expected results are computed **independently** of crawl and of the SQLite code
(`blockgen.expected_results` walks the chain from the raw blk files itself).

## Quick start

```bash
bash testkit/run_all.sh crawler/build/crawl
```

Ends with `ALL CHECKS PASSED` or `SOME CHECKS FAILED`.

The checks import `datagen`, so they run on the interpreter it is installed
into: `.venv/bin/python3` by default, or `$PYTHON` when set.

## One thing here is not a check

`serve.py` serves the workspace for the viewer. It is the stock
`http.server` with `Cache-Control: no-store` added, because that header is the
difference between reloading a page and reloading the files it is built from.
It takes a port, defaults to 8000, and listens on loopback only.

```bash
python3 testkit/serve.py   # then open http://127.0.0.1:8000/viewer/
```

## What is covered

| Script | What it checks |
|---|---|
| `make_edge_cases.py` + `check_crawl.py` | crawl on: complete file, raw zero padding (Core's real preallocated tail), obfuscated padding, unobfuscated file, random garbage after the last block (must fail), real mainnet blocks 0 and 1 (block hashes equal the RPC hashes; `prev_hash` of block 1 equals genesis) |
| `make_chain.py` + `pipeline_check.py` | load → `chain.db`/main chain → daily amounts, value bands, fees and coins → JSON exports, against the independent expectation, and every spent coin of the main chain against the coins put into the `rev*.dat` files. Options build the hard cases: `--orphan` (stale block in the same file as the one that won, with the same payments, one more and a 5000 BTC tx), `--duplicate` (same block in two files), `--out-of-order` (parent stored after its children), `--shuffle` (download order), `--midnight` (block at exactly 00:00:00 UTC) |
| `pipeline_check.py --crash-after N` | crash while processing the N-th database in the amounts aggregation, then resume: result must equal a clean run |
| `grow_chain.py` + `pipeline_check.py --keep` | new blocks appended to the newest blk file (after a sync): incremental update must match |
| `make_chain.py --late-undo N` + `pipeline_check.py --awaiting N` | the last N undo records of the first file missing: the file must stay on the waiting list, its coins must be absent rather than wrong, and all of them must be there once the records arrive |
| `guard_check.py` | SSD thermal guard: NVMe sensor discovery on fake `/sys` trees (both kernel layouts, no NVMe), pause/continue thresholds |
| `fake_node.py` + `datagen.node_main_chain` | the main-chain hashes fetched over RPC and written out: the dumped file, read back, must equal the independently computed main chain, orphans excluded |
| `datagen.tx_size_from_files` | the same counts rebuilt from the `.dat` files with no database involved, against the same independent expectation: the orphan must stay out and the doubled block must be counted once |
| `datagen.node_day` | one UTC day summed straight from the node, with no file and no database: the output total and the fees to the satoshi, the band counts, the median fee rate and the coins created and spent, against the same independent expectation |
| `fake_node.py` | fake bitcoind RPC serving a synthetic chain, for the hash dump and the day check |

Run the pipeline tests also with `TZ=Europe/Bucharest` (run_all does): all dates must be UTC
regardless of the machine's clock.

## Status

Last run 2026-12-27: **ALL CHECKS PASSED**.

The expectations are the reference, not the implementation: `expected.json` and
the scenarios are computed without running the pipeline, so a check that passes
says the pipeline agrees with an independent answer rather than with itself.
Keep it that way when a check is added.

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

## Files

- `blockgen.py` — shared helpers: block/tx builder, undo records, XOR obfuscation like Core 28+, blk reader, independent expectation
- `make_chain.py`, `grow_chain.py`, `make_edge_cases.py` — scenario generators
- `check_crawl.py`, `pipeline_check.py`, `guard_check.py` — checks
- `fake_node.py` — fake RPC node
- `run_all.sh` — runs everything
