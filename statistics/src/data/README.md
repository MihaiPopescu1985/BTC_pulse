# Data Retrieval Guide

## Purpose

`query.py` is the orchestration script for the BTC data-retrieval pipeline that starts from raw Bitcoin `blk*.dat` files and produces:

- per-file SQLite databases (`blkNNNNN.db`)
- aggregated on-chain features (`btc_amounts.db`, daily tx-size distribution)
- BTC data inputs for the local `statistics/data` directory

`binance.py` is used by `query.py` to fetch daily BTC/USDT candles from Binance.

## Files

- `src/data/query.py`: main retrieval pipeline
- `src/data/binance.py`: Binance REST fetch helper

Reading the published datasets is no longer done here. `loaders.py` has moved
to the `datagen` layer as `daily_price.py`, one module per dataset named after
the file it owns: import `datagen.daily_price`, which validates the payload and
is covered by tests. See `datagen/README.md` for the migration status.
- `src/data/verify_day.py`: independent per-day check against the node (see below)
- `src/data/dump_mainchain.py`: dumps the main-chain block hashes (height 0..tip)
  from the node's RPC to a text file, one hash per line
- `src/data/build_daily_tx_size.py`: rebuilds `daily_tx_size.json` straight from the
  `blk*.dat` files via the `crawl` binary, keeping only main-chain blocks. Needs the
  hash list from `dump_mainchain.py`; this is the path that bypasses the SQLite
  databases entirely (see below)

## End-to-end workflow

Running `python3 src/data/query.py` executes:

1. `prepare_data()`
2. `export_data()`

### 1) prepare_data()

Runs three steps in order:

1. `parse_dat_file()`
   - Parses `blk*.dat` files from `DAT_FILES`
   - Creates missing per-file databases in `DATABASE_FOLDER`
   - Imports crawler SQL output into SQLite (`block`, `tx`, `out`)
2. `build_main_chain()`
   - Copies every per-file database's blocks into `chain.db`; a block written to
     two `blk*.dat` files keeps the first file it was seen in, which becomes its
     canonical database
   - Rebuilds `chain.main_chain` (height, hash, db_file) by walking the
     `prev_hash` links forward from genesis, then back from the highest block
   - Leaves out the newest `MIN_CONFIRMATIONS` (6) blocks until they are settled,
     and skips blocks after a gap until the gap is filled
   - Stale (orphan) blocks stay out of `main_chain`, so the aggregates below
     count main-chain blocks only
3. `get_day_btc_amount()`
   - Updates daily BTC amount aggregate database (`btc_amounts.db`)

### 2) export_data()

- Exports daily amount JSON
- Exports daily transaction-size bucket JSON
- Updates daily price JSON from Binance
- Writes all three files directly into `statistics/data`
- Does not copy data into any sibling project under `BTC_PULSE`

## Verifying a day against the node

`verify_day.py` recomputes one UTC day's totals from the Bitcoin node over
JSON-RPC, using neither `crawl` nor the SQLite databases. It is the only check
here that is independent of this pipeline, so it is what settles whether the
exported data is right.

```bash
python3 src/data/verify_day.py 2025-06-15
```

It prints the block and transaction counts, the summed outputs (comparable with
`daily_amounts.json` and the `days` view of `btc_amounts.db`) and the transaction
size buckets (comparable with a row of `daily_tx_size.json`).

Two things to keep in mind:

- The node must be running with its RPC server enabled, and the script reads
  `<datadir>/.cookie` for authentication. `bitcoin-qt` needs `server=1`.
- It fetches one block per request and drops it before the next, because a
  recent block decoded to JSON is tens of megabytes and requesting a whole day
  at once can exhaust the RAM. Do not batch the `getblock` calls back together.

The last day of any export is normally partial: it is still in progress, and
`build_main_chain()` holds back the newest `MIN_CONFIRMATIONS` blocks. Expect a
day verified at the edge of an export to come out short.

## Rebuilding daily_tx_size.json from the .dat files

`export_daily_tx_sizes()` in `query.py` reads the per-file SQLite databases and
appends only days it has not exported yet, tracking progress in the config key
`last_tx_size_db_parsed`. It does not look at the contents of the output file, so
if `daily_tx_size.json` is deleted or truncated it is *not* rebuilt: the next run
appends from wherever the counter stands and the history stays missing.

The recovery path goes around the databases entirely, straight from the raw
blocks:

```bash
# 1) the main-chain hash list, from the running node
python3 src/data/dump_mainchain.py \
    --datadir /media/mihai/Expansion/bitcoin-data \
    --out mainchain_hashes.txt

# 2) parse every blk*.dat with `crawl ... stats` and sum per day
python3 src/data/build_daily_tx_size.py \
    --blocks /media/mihai/Expansion/bitcoin-data/blocks \
    --mainchain mainchain_hashes.txt \
    --out data/daily_tx_size.json
```

Step 2 caches each parsed file under `<out>.cache/`, so an interrupted run
resumes and later runs only re-read new or grown files. The hash list filters out
stale/orphan blocks, which is why the two steps belong together: without it the
sums double-count competing blocks at the same height.

Verify the result on a few days with `verify_day.py` before trusting it.

## Runtime dependencies

Python packages/modules:

- stdlib: `sqlite3`, `datetime`, `pathlib`, `json`, `subprocess`, `os`, `shutil`
- third-party: `requests` (via `binance.py`)

External commands:

- `sqlite3`
- crawler binary (`crawl`)

## Current configured paths (hardcoded)

From `src/data/query.py`:

- dat files: `/media/mihai/Expansion/bitcoin-data/blocks`
- database folder: `/media/mihai/BTC/db`
- crawler binary: `/media/mihai/BTC/db/crawl`
- main-chain database: `/media/mihai/BTC/db/chain.db`
- amounts database: `/media/mihai/BTC/db/btc_amounts.db`
- query config: `/media/mihai/BTC/db/.btc_query_config`
- statistics data output: `<repo>/statistics/data`

The split is deliberate: the node and its `blk*.dat` files live on the HDD
because the node writes continuously, while the databases live on the SSD
because they are written once and then only read.

## Configuration file expectations

The config JSON (`.btc_query_config`) tracks incremental processing pointers, including:

- `last_dat_file_parsed`
- `last_day_amount_db_parse`
- `last_day_amount_datetime_parse`
- `last_tx_size_db_parsed` (added when tx-size export runs)

## Reproducibility on another machine (from only `.dat` files)

Minimum needed:

1. Build `crawl` from [this repository](https://github.com/MihaiPopescu1985/Bitcoin-crawler/tree/main).
2. Place `crawl` where `query.py` expects it, or update path constant.
3. Ensure `sqlite3` and Python dependencies are installed.
4. Provide writable dat/db/config locations.

No manual bootstrap is needed: `.btc_query_config`, `btc_amounts.db` and
`chain.db` are each created on first use with their expected schema.

## Further cleanup

1. Replace hardcoded paths with env vars or CLI args.
2. Keep retrieval logic scoped to local `statistics/data` only.
3. Preserve independence from any sibling project in the BTC_PULSE repository.
