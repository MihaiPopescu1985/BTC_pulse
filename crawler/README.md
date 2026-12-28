# BTC Crawler

## What this project does

`crawler` parses Bitcoin `blk*.dat` files and streams parsed data to `stdout`.
Given the paired `rev*.dat` undo file as well, it also attributes every spent
coin to the block, transaction and input that spent it (see
[Spent coins](#spent-coins-rev-files) below).

The parser reads block headers and transactions, computes hashes, and emits one of three output formats:

- `sql` mode (default): SQL `INSERT` statements for `block`, `tx`, and `out`
  (plus `spent`, when a rev file is paired)
- `debug` mode: verbose human-readable parsed fields
- `stats` mode: one JSON row per block of transaction-size buckets

This is intended for fast offline ingestion/inspection of raw blockchain block files.

## Core flow

1. `src/main.c` opens a `.dat` file and selects exporter mode.
2. `src/blk_dat_parser.c` parses blocks and transactions from the binary stream.
3. `src/export_dispatch.c` routes each `export_*` callback to the active backend.
4. Backend writes formatted output to `stdout`.

## Runtime exporter selection

The same `crawl` binary supports both backends at runtime.

- CLI argument: `./build/crawl <dat-file> [sql|debug|stats]`
- Environment variable: `CRAWL_EXPORT_MODE=sql|debug|stats`

Examples:

```bash
./build/crawl tests/blk01985.dat
./build/crawl tests/blk01985.dat debug
CRAWL_EXPORT_MODE=debug ./build/crawl tests/blk01985.dat
```

If both are set, the CLI argument takes precedence.

## Build

Requirements:

- `gcc`
- OpenSSL development headers/libs (`libcrypto`)
- POSIX environment (Linux/macOS shell)

Build:

```bash
make
```

Output binary:

- `build/crawl`

## Typical SQL usage

Generate SQL from a dat file:

```bash
./build/crawl /path/to/blk01985.dat > blk01985.sql
```

Pipe directly into SQLite:

```bash
(
  echo "BEGIN TRANSACTION;"
  echo "PRAGMA foreign_keys = ON;"
  ./build/crawl /path/to/blk01985.dat
  echo "COMMIT;"
) | sqlite3 blk01985.db
```

## Spent coins (rev files)

Bitcoin Core writes, beside each `blkNNNNN.dat`, a `revNNNNN.dat` holding the
undo data for the blocks in it: for every non-coinbase transaction, the coins
its inputs spent -- amount, script, the height the spent output was created
at, and whether it was a coinbase output. That is the one thing the blk file
alone cannot say, and it is what coin-age and value-destroyed questions need.

Pairing is opt-in, so existing invocations keep producing exactly the output
they produce today:

```bash
./build/crawl /path/to/blocks/blk01985.dat sql --rev /path/to/blocks/rev01985.dat
./build/crawl /path/to/blocks/blk01985.dat sql --rev-auto   # rev01985.dat beside it
```

The same XOR de-obfuscation applies to the rev file (`--xor`, `--no-xor`, or
the `xor.dat` beside the blk file): Core obfuscates the whole blocks
directory with one key.

A rev record names no block. Its checksum is the double SHA256 of the
*previous* block's hash and the serialized undo data, so siblings share the
checksum key and order in the file is connection order, not blk order --
after a reorg the two differ. The crawler therefore walks the blk file twice:
once to index every block's hash, parent hash and transaction/input shape,
then, after matching, once to print. A record is attributed to a block only
when exactly one block fits its shape *and* verifies its checksum. Order only
decides where the search for a record starts, which is what keeps the early
files, full of identical coinbase-only shapes, from taking hours. Nothing is
printed until matching is done; stderr says so meanwhile. Anything
else is reported on stderr and left unattributed rather than guessed:

- a record matching no block (orphan undo data, or the wrong rev file)
  makes the crawl exit `2`, unless `--rev-allow-orphans` downgrades it to a
  warning; matched coins are still emitted either way;
- a record fitting two sibling blocks equally is reported the same way;
- a block with no record is not an error -- a block Core never connected
  has no undo data, and the genesis block never had any. The stderr summary
  counts them: `Rev pairing: N of M records attributed, K blocks without
  undo data.`

In `sql` mode each spent coin follows its block's `tx`/`out` rows:

```sql
insert into spent (block_hash, tx_hash, tx_index, input_index,
                   prev_tx_hash, prev_vout, amount, pub_key, height, coinbase)
values (X'...', X'...', ..., ..., X'...', ..., ..., X'...', ..., ...);
```

`amount` is satoshi and `pub_key` the spent output's script, under the same
column names as `out`, so `spent.prev_tx_hash = out.tx_hash and
spent.prev_vout = out.count` joins a spent coin back to the output it
restores, and `spent.tx_hash = tx.hash` to the transaction that spent it.
Hashes are display byte order, like the existing tables. `height` and
`coinbase` describe the spent output, not the spender. Creating the `spent`
table is the consumer's job, as with `block`/`tx`/`out`.

In `debug` mode each spent coin is one `Parsed spent coin: ...` line. In
`stats` mode the records are verified and orphans reported, but spent coins
are not emitted: the stats document is one fixed-shape row per block and has
no column for them.

### More columns: `--details`

`--details` adds to the `sql` output what the plain rows leave out, with or
without a rev file:

```sql
insert into block (hash, prev_hash, time, bits, size, coinbase) values (...);
insert into tx (block_hash, hash, size, weight) values (...);
update block set undo = 1 where hash = X'...';
```

`bits` is the header's difficulty target in its compact form, `size` is in
bytes, and `coinbase` is the coinbase transaction's script sig: the block's
height in later blocks, and whatever the miner wrote. `weight` is Core's (BIP
141), and a fee rate is the fee over a quarter of it. The `update` follows a
block's spent coins once its undo record was found, also when it spent
nothing, so a block that spent nothing can be told from one whose undo data is
missing.

It is opt-in because the statements name columns the tables have to have. The
other modes refuse it.

### Reading a rev file on its own

A rev file can also be read without its blk file, to see every field it
stores:

```bash
./build/crawl /path/to/blocks/rev00000.dat debug
```

A file is taken for a rev file by its name, `rev*`. Lines starting `Parsed`
are what the file stores -- byte fields in hex and file order, counts as
numbers -- and lines starting `Decoded` are what the compressed field above
them means:

```
Parsed magic number: F9BEB4D9
Parsed undo size: 26000000
Parsed undo transaction count: 00000000000000000001
Parsed spent coin count: 00000000000000000001
Parsed height and coinbase code: 13
Decoded height: 00000000000000000009
Decoded coinbase: 00000000000000000001
Parsed version dummy: 00
Parsed compressed amount: 32
Decoded amount: 00000000005000000000
Parsed script type: 05
Parsed compressed script: 11DB93E1DCDB8A016B49840F8C53BC1EB68A382E97B1482ECAD7B148A6909A5C
Decoded public key size: 00000000000000000067
Decoded script public key: 410411DB93...B412A3AC
Parsed undo checksum: 1825EE89BB31DD49E9D16073ED103186680543E17BBA9E5DA7B32D449FFF94F4
```

There is no block hash, transaction id or input index because the file holds
none; pairing it with the blk file is what adds them. Checksums are printed,
not verified, since verifying one takes the previous block's hash. Only
`debug` mode reads a rev file alone.

### Format notes

Two format notes, both verified against Core's source rather than memory.
The undo `Coin` is not the chainstate `Coin`: after the height/coinbase code
there is, when the height is above zero, a dummy zero where old versions
stored the transaction version, so no `tx_version` column is emitted --
inventing one would publish a number Core stopped writing. And the counts
are CompactSize while the coin fields are Core's VARINT (big-endian
base-128 with an offset); confusing the two decodes plausible-looking
garbage, which is why the tests encode fixtures independently.

## Benchmark snapshot

This benchmark is only a reference point. Runtime depends on CPU, storage speed, kernel, compiler, and current system load.

Benchmark fixture:

- Input file: `tests/blk01985.dat`
- Input size: `133,521,047 bytes` (~128 MiB)

Command profile:

- Build flags: `-O3 -march=native -DNDEBUG -flto`
- Runtime command:
`./build/crawl tests/blk01985.dat [sql|debug]`
- Timing method: shell `time`, 5 runs, output redirected to `/dev/null`

Measured output volume:

- SQL mode: `932,915` lines, `199,899,261` bytes
- Debug mode: `8,686,021` lines, `604,436,703` bytes

Measured runtime (this machine):

- SQL mode average: `2.697 s` (runs: `2.759, 2.737, 2.639, 2.683, 2.669`)
- Debug mode average: `3.019 s` (runs: `3.104, 3.069, 2.977, 2.968, 2.977`)

Reference machine info:

- OS: `Linux 6.1.0-42-amd64 x86_64`
- CPU: `Intel(R) Core(TM) i5-8300H CPU @ 2.30GHz` (4 cores / 8 threads, up to 4.00 GHz)
- RAM: `15 GiB`

How to extend benchmarks:

- Add more fixtures under `tests/` (small, medium, large)
- Add a script that runs each fixture in both modes and logs:
  - input size
  - output size
  - average/median runtime across N runs
  - output hash for SQL mode regression stability

## Tests

Testing requires the presence of the file `tests/blk01985.dat`.  
This is the `.dat` file from the blockchain, not included in the repo because of its size.  

```bash
cp /media/mihai/Expansion/bitcoin-data/blocks/blk01985.dat tests/
cp /media/mihai/Expansion/bitcoin-data/blocks/xor.dat      tests/
```

`tests/*.dat` is gitignored, so the copies do not show up as changes. Without
the fixture, `make unit-test` fails on four `[FAIL]` lines about a file it could
not open; the Simple Runner button checks for it first and says so.

Bitcoin Core v28+ XOR-obfuscates the block files, so copy the node's
`blocks/xor.dat` to `tests/xor.dat` as well; the crawler loads the key from next
to the `.dat` file. Without it, parsing stops on the first magic number
(`Expected F9 byte but found ...`). A key can also be given explicitly with
`--xor <hexkey>`, and `--no-xor` forces the file to be read as-is.  

Run unit tests:

```bash
make unit-test
```

Unit test binaries:

- `build/test_blk_dat_parser`
- `build/test_block_common`
- `build/test_main`
- `build/test_rev_parser` -- builds its own blk/rev fixtures in memory, so
  it needs no block file from a real node
- `build/test_rev_debug` -- likewise; checks the fields of a rev file read alone

Run integration test:

```bash
make integration-test
```

Integration test checks:

- SQL output hash for `tests/blk01985.dat`. The expected hash in
  `tests/run_integration_test.sh` is tied to one specific fixture *and* to the
  SQL the exporter emits, so re-baseline it with
  `./build/crawl tests/blk01985.dat | sha256sum` whenever either changes. An
  intended change to the `insert into` statements will fail this test until it
  is re-baselined, which is exactly what it is for.
- non-zero exit on a truncated fixture

Run full test suite:

```bash
make test
```

Clean build artifacts:

```bash
make clean
```

## Project structure

- `src/main.c`: CLI entrypoint and mode selection
- `src/blk_dat_parser.c`, `src/blk_dat_parser.h`: block/transaction parser core,
  plus the observer hook rev pairing reads block structure through
- `src/rev_dat_parser.c`, `src/rev_dat_parser.h`: undo-record parser
  (framing, checksum, coin decoding)
- `src/rev_debug.c`, `src/rev_debug.h`: every field of a rev file as text
- `src/paired_parse.c`, `src/paired_parse.h`: blk/rev matching and spent-coin
  attribution
- `src/export_dispatch.c`: runtime dispatch to active exporter backend
- `src/export_block.c`: SQL exporter backend
- `src/export_debug.c`: debug-text exporter backend
- `src/export_stats.c`: per-block transaction-size-bucket exporter (`stats` mode)
- `src/export_block.h`: shared exporter API
- `src/block_common.c`, `src/block_common.h`: shared output-buffer utilities
- `src/xor_reader.c`, `src/xor_reader.h`: de-obfuscates block files with `blocks/xor.dat`
- `tests/`: unit and integration tests plus test fixtures

This subproject is C only: it reads `blk*.dat` (and, when asked, the paired
`rev*.dat`) and writes text. It has no idea what consumes that text, and
nothing here should acquire one.
