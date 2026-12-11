# datagen

The data generation layer of BTC_pulse. It sits between the crawler and the
analysis layer:

```
crawler/      C. Reads blk*.dat, writes text.                 Stable.
datagen/      Syncs the databases, publishes the datasets.    <- this
statistics/   Features, models, signals, dashboards.          Expected to change often.
```

## What it owns

- **The databases.** The per-file SQLite databases, the `main_chain` table in
  `chain.db`, `btc_amounts.db` and `btc_tx_size.db`. It is the only thing that
  writes them.
- **The published datasets.** `daily_price.json`, `daily_amounts.json` and
  `daily_tx_size.json`, created and kept up to date.
- **The readers for those datasets.** Validated, one module per dataset,
  named after the file it owns: `daily_price.py` reads `daily_price.json`. Everything
  above this layer reads the datasets through these, never by parsing the JSON
  itself. That rule is the point: a hand-rolled parser is how a contaminated
  dataset once passed through with 5 usable values out of 6534 and exit code 0.
- **Verification and recovery.** Checking a day against the node, fetching the
  node's own list of main-chain block hashes, and rebuilding a dataset straight
  from the raw `.dat` files when the databases cannot be trusted.
- **The hardware facts.** Paths to the block files and databases, and the drive
  thermal guard.

### One transaction, one day

A transaction is counted on the UTC day of the block holding it, and a
transaction hash is stored once. Two pairs of main-chain blocks carry the same
coinbase transaction: heights 91812 and 91842, which fall on the same day, and
91722 and 91880, which do not. For the second pair the count therefore lands on
one of the two days rather than on both, and which one follows from the
database, where the first block parsed keeps the transaction.

The previously published `daily_tx_size.json` puts that one transaction on
2010-11-15 while the databases put it on 2010-11-14, which is the only
disagreement between the two across 1194 compared days.

Counting from the block files cannot make that choice at all. The crawler says
how many of a block's transactions fall in each band, not which, so what is
counted there is appearances rather than distinct transactions, and a duplicated
coinbase is counted once per block holding it. Measured on 2026-12-11 over
1062 fully covered days, that is the whole of the difference: 1061 days
identical, and 2010-11-14 higher by two in the 10-100 BTC band. The arithmetic,
read out of the files and the databases:

| | 10-100 BTC entries on 2010-11-14 |
|---|---|
| blocks 91722, 91812, 91842 hold `e3bf3d07` once and `d5d27987` twice | 3 |
| the databases keep `e3bf3d07` under 91722 and `d5d27987` under 91842 | 2 |
| the published file keeps only `d5d27987`, having filed the other on the 15th | 1 |

So the two routes answer slightly different questions, and only for these two
transactions in the chain's whole history.

### Two answers to one question

Which blocks are on the main chain is answered twice here. `main_chain.py`
derives it from the parent links in the parsed block files; `node_main_chain.py`
asks a running node, which derives it from its own validated state. The two
share no code, no file and no library, so an agreement between them means the
answer was reached twice over rather than reached once and copied.

The node's answer is kept as plain text, one hash per line, the line number
being the height. Not a database: a list readable by eye, by `diff` and by
anything else means a disagreement cannot be an artefact of a reader the two
sides share. That one promise -- line number is height -- is also why there is no
option to begin part way up the chain. A file starting at a height other than
zero would be indistinguishable from a complete one.

The list is fetched whole every time rather than extended. The recent end of the
chain can be replaced, and an extended file would keep hashes the node has
abandoned -- which is one of the disagreements it exists to reveal.

Measured on 2026-12-11: all 978107 heights in `chain.db` matched the node hash
for hash, with the node 1614 blocks further along. The whole fetch took 8.2
seconds at some 128000 hashes a second.

A day works the same way. `node_day.py` sums every output of every transaction
in the day's blocks and files each transaction by its total, taking both
definitions from the datasets that publish them, and asks only the node. Three
days from different eras, measured the same day:

| Day | Blocks | Transactions | Bands | Total |
|---|---|---|---|---|
| 2010-07-15 | 624 | 1330 | match | 117048.92 BTC, exact |
| 2013-03-16 | 175 | 34187 | match | 2307843.52784687 BTC, exact |
| 2016-06-15 | 152 | 259202 | match | 2299856.85704804 BTC, exact |

Exact to the satoshi, both numbers, against both published datasets. Amounts
arrive as decimal strings and stay decimal the whole way; a float would have
lost the last digits of those totals.

## What it does not own

Anything under `statistics/out`: features, targets, models, signals,
dashboards. Nothing here imports from the analysis layer, and the modelling
stack stays out: no scikit-learn, scipy, joblib or matplotlib. A change that
wants one of those belongs on the other side of the boundary.

pandas is the one concession, and only at the surface: the published readers
return a DataFrame because that is the contract their callers already depend on.
The validation underneath is pandas-free, so the generator can check what it
writes without pulling anything in.

## Install

```bash
# from the repository root, into the shared virtualenv
.venv/bin/pip install -e ./datagen
```

Editable, so the working tree is what runs. After that `from datagen.daily_price
import ...` resolves from any working directory.

The code lives in `src/`, while the import name stays `datagen`: `pyproject.toml`
maps the two with `package-dir`. Without that mapping the package would be
importable as `src`, which collides with the `src` package inside `statistics/`.

Dependencies are declared here rather than inherited: the standard library plus
`requests`, and `pytest` for the tests.

## Using it

Nothing is re-exported at package level on purpose. Import the module that owns
the dataset and call through it, so a call site reads as a sentence:

```python
from datagen import daily_price

frame = daily_price.load()
closes = daily_price.load_close()
```

That keeps what depends on what visible, and keeps the module name from being
repeated inside every function name it holds.

The two phases have a command line of their own:

```bash
python -m datagen              # both phases, in order
python -m datagen databases    # the databases, from the block files
python -m datagen datasets     # the datasets, from the databases
```

The verification tools are not phases -- they are run by hand, against a node,
when something needs checking -- so each has its own:

```bash
python -m datagen.node_main_chain --help
python -m datagen.tx_size_from_files --help
python -m datagen.node_day 2016-06-15
```

The rebuild writes beside the databases rather than into `datasets/`. It is
something to compare the published dataset against, and overwriting that is a
thing to ask for rather than to get by default.

## Tests

```bash
cd datagen && ../.venv/bin/python -m pytest
```

Tests run with no real node, no databases and no network access. Anything
needing one of those builds its own temporary file, or is not tested here. The
one exception is the node conversation, which is answered by a stand-in server
on a loopback port: what it checks is the conversation, not the chain.

`ObsoleteWarning` is configured as an error: a function marked obsolete that
something still calls shows up as a failing test, not as console noise. It is a
`UserWarning` subclass rather than a `DeprecationWarning` precisely so that it
cannot be ignored by default.

## Migration status

Functionality moves one piece at a time. A piece is copied here with its tests
first; the old implementation is marked obsolete and keeps working until the new
one has replaced it everywhere, and is then deleted. So the old path stays usable
right up to the moment it is removed.

| Functionality | Lines | New home | Status |
|---|---|---|---|
| Daily price dataset | 189 | `daily_price.py` | **done** (71 tests) |
| Daily amounts dataset | 16 | `daily_amounts.py` | **done** (29 tests) |
| Daily tx-size dataset | 20 | `daily_tx_size.py` | **done** (36 tests) |
| Shared field checks | — | `validation.py` | **done**, used by all three |
| Running the two phases | 24 | `pipeline.py`, `__main__.py` | **done** (15 tests, `python -m datagen`) |
| Talking to a node | — | `node_rpc.py` | **done** (47 tests) |
| Main-chain hash dump | 251 | `node_main_chain.py` | **done** (41 tests) |
| tx-size rebuild from `.dat` | 190 | `tx_size_from_files.py` | **done** (51 tests) |
| Per-day verification against the node | 110 | `node_day.py` | **done** (53 tests) |
| Binance price fetch | 81 | `binance_candles.py` | **done** (65 tests) |
| Dataset paths | — | `paths.py` | **done** (points at `datasets/` in the workspace root) |
| Block/database paths | — | `paths.py` | **done** (17 tests, configured by environment) |
| Drive thermal guard | 51 | `thermal_guard.py` | **done** (19 tests) |
| Resumable sync progress | 11 | `sync_progress.py` | **done** (23 tests) |
| Read-only database access | 13 | `databases.py` | **done** (23 tests, with the shared write and progress mechanics) |
| Block files into databases | 118 | `block_files.py` | **done** (23 tests) |
| Main chain resolution | 41 | `main_chain.py` | **done** (30 tests) |
| Per-day output totals | 127 | `amounts_database.py` | **done** (21 tests) |
| Publishing the amounts dataset | 35 | `daily_amounts.py` | **done** (shared writer, 28 tests with the other two) |
| Updating the price dataset | 33 | `daily_price.py` | **done** |
| Transaction size bands | — | `daily_tx_size.py` | **done** (label and band together) |
| Per-day counts by band, and publishing them | 73 | `tx_size_database.py`, `daily_tx_size.py` | **done** (32 tests) |

Every row is done, so nothing in `statistics/src/data/` is still the live
implementation of anything. What remains there is marked obsolete and kept
working until it is deleted, along with the dead code that was never going to be
migrated.

The daily-price reader was the first piece. Its 12 call sites in `statistics`
now import from here, the old module is gone, and the switch was verified by
re-running the analysis chain: all 27 artifacts under `statistics/out` came out
byte-identical.

The two on-chain readers replace `_load_amounts` and `_load_tx_size`, private
parsers inside `statistics/src/core/run_onchain_features.py`. Those are marked
obsolete and still in use; they will be removed, and their caller switched over,
in the deletion phase once every functionality lives here.

One invariant neither reader can check on its own is covered by a test: the two
on-chain datasets are built from the same main chain, so they hold exactly the
same days. That is what a truncated export breaks, and a per-file check cannot
see it.
