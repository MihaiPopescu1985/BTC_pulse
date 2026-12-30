# datagen

The data generation layer of BTC_pulse: it turns the crawler's text into the
databases, and the databases into the published datasets. Everything downstream
reads those datasets and nothing else from here. `GUIDELINES.md` in the
workspace root has the layer rules.

## What it owns

- **The databases.** The per-file SQLite databases, the `main_chain` table in
  `chain.db`, `btc_amounts.db`, `btc_tx_size.db`, `btc_fees.db`,
  `btc_coins.db`, `btc_coin_age.db` and `btc_balances.db`. It is the only thing
  that writes them.
- **The published datasets.** `daily_price.json`, `daily_amounts.json`,
  `daily_tx_size.json`, `daily_fees.json`, `daily_coins.json`,
  `daily_addresses.json`, `daily_range_forecast.json` and
  `daily_range_forecast_2.json`, created and kept up to date.
- **The catalogue, and the page that states it.** `catalog.json` beside the
  data, a schema per dataset, and `viewer/catalog.html` -- the one file this
  layer writes that is not data. It is written here because the catalogue it
  states moves every hour, with the coverage and the odd days it describes: a
  page that fetched the JSON and drew it said nothing at all to a reader that
  runs no scripts, and a page written anywhere else would be a second
  description, free to drift from the one published with the data. Nothing on
  it is typed that the catalogue says, and a test regenerates it. The page
  states each dataset twice, once in prose and once in schema.org for whatever
  indexes rather than reads; both come from the same catalogue, and the second
  is below.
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

### One block file, one database

`block_database.py` stores a block file as five tables: `block`, `tx`, `out`,
`spent` and `shared`. A block and a transaction are numbered, and the other
tables refer to the number. A foreign key holds a full copy of what it points at, so
pointing at a 32-byte hash wrote each hash once per output and again in the
index over them.

- **The numbers are local to a database.** Across databases a transaction is
  its hash, which is why `spent` names the output it spent by hash.
- **Scripts are stored and addresses are not.** `addresses.py` derives one when
  it is asked for. A script that only carries data is stored as `NULL`, with
  its amount: it can never be spent, and the block file still has it.
- **`block.undo` says whether the coins a block spent are known.** The node
  writes them separately and possibly later, so a block without them is not a
  block that spent nothing. The genesis block never gets them.

Databases of another layout are refused before anything is written, and left as
they are: a layout is not converted in place, it is built again in a directory
of its own.

### Building all of them

A first build loads every block file, which takes most of a day. It goes into
an empty directory that holds only the crawler:

```bash
mkdir /path/to/new && cp crawler/build/crawl /path/to/new/
DATAGEN_DATABASE_DIR=/path/to/new python -m datagen databases --at-once 2
```

- **It can be stopped at any moment**, and the same command goes on from the
  last file recorded. The files that were being loaded are loaded again.
- **Two at once is enough.** Estimated on 2026-12-25 from 14 files, the whole chain
  takes 15 hours at two and 13 at four, before any pause for heat.
- **It stops with 20 GB left on the drive**, rather than filling it.
- **It pauses at 90 °C on the processor** and goes on below 75 °C. That is
  looked at between files, so a file that has started is finished first and the
  processor can pass 90 °C while it is.

### Checking all of them

```bash
python -m datagen.verify_databases --at-once 3   # hours; the node has to be running
```

None of the checks trusts how the databases were made:

- **The rules on money.** No transaction creates more than it spends, and no
  reward is more than the subsidy and the fees. A coin that was made in the same
  file is also compared with its output: one comes from the undo file and the
  other from the block file.
- **A sample of blocks**, compared with the node's `getblock` field by field.
- **The unspent coins.** Every output less every coin spent has to be the number
  of coins the node lists as unspent, and their value to the satoshi. One coin
  missing anywhere in the chain shows here.

### What was spent, per day

```bash
python -m datagen.spending_databases --at-once 4
```

Fees, coins created and spent, and the age of coins each need every block
database read from end to end. They are read together, once. The first run
covers the whole chain: measured on 2026-12-27 on 12 files spread over it, 2.6
seconds a file at three at once and 2.1 at four, which is about four hours
before any pause for heat. Later runs read only what changed, so every sync does
it as part of `python -m datagen`, and the command is for a first run or a rebuild.

- **It can be stopped at any moment** with Ctrl+C, and the same command goes on
  from there.
- **Nothing else may update the databases while it runs.** They are opened with
  the promise that they do not change. The run looks at `chain.db` before it
  stores anything, and stops if it is another file than at the start.

### What every address holds

```bash
python -m datagen.balances_database --at-once 3
```

What an address holds at the end of a day depends on every block before it, so
this is the one step that cannot add up what each database says on its own. It
goes through the whole chain once, keeps what every address held two days before
the newest one in `btc_balances/`, and later runs go on from there. Every sync
does it as part of `python -m datagen`, and the command is for a first run or a
rebuild.

- **The first run is long, and later ones are not.** Measured on 2026-12-29: three
  and a half hours at three at once, with the pauses for heat, and then 35 seconds
  for the blocks of nine hours. A first run needs about 60 GB beside the databases
  while it runs, and stops with 20 GB left. What is kept takes about 1 GB.
- **It can be stopped at any moment**, and the same command goes on from there.
- **A process needs about 1.2 GB of memory** in the second half of a first run.
- **A total can differ from the coin-age database on some days.** A block that states
  an earlier day than the one before it is counted here on the later day, because
  an address cannot spend what it does not have yet. Measured on 2026-12-29, the
  bitcoin held agrees to the satoshi on 6529 of 6564 days, and the other 35 are
  exactly the days on which a block states an earlier time over midnight.
- **The total is what the node says.** All bitcoin held at height 982074 was
  20,131,254.18760256 BTC, and the node gave the same for its unspent coins. How it
  is split between addresses is not checked against the node, which lists coins.

### Two blocks at the same height

Two miners can find a block at the same height, and the two hold mostly the same
transactions. A transaction is stored once, under the block it was first read
from, which can be the one that lost. So `shared` lists every block that holds a
transaction found in more than one, and `shared_transactions.py` moves each to the
block on the main chain, before anything is counted.

It was written on 2026-12-29, after two blocks at height 982106 were stored in one
file and 4148 of the 5026 transactions of the winner were not counted. It was the
first time since the databases were built: a node that catches up is only given
the blocks that won. A database loaded before that day has no such list, and gets
one if its file is loaded again.

### Undo data that arrives late

The node writes the coins a block spent when it connects the block, which can
be after it has started the next block file. So a file that has been passed is
not always finished, and `chain_database.py` names the ones to load again.

- **It waits only for blocks that count.** A stale block may never have been
  connected, and waiting for one would load its file on every run for ever. It
  is waited for until another block has settled at its height, because before
  that it can still win.
- **A block whose place is unknown is waited for.** Loading a file once too
  often costs seconds; giving up too early leaves spent coins missing without
  a word.
- **An undo record that fits no block is reported, not fatal.** It can be
  the data of a block the file does not hold yet. A main-chain block left
  without its data still shows, because its file stays on the list.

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
in the day's blocks, files each transaction by its total, works out the fees and
their median rate, and counts the coins created and spent. It takes the
definitions from what publishes them, and asks only the node. Three days from
different eras, measured the same day:

| Day | Blocks | Transactions | Bands | Total |
|---|---|---|---|---|
| 2010-07-15 | 624 | 1330 | match | 117048.92 BTC, exact |
| 2013-03-16 | 175 | 34187 | match | 2307843.52784687 BTC, exact |
| 2016-06-15 | 152 | 259202 | match | 2299856.85704804 BTC, exact |

Exact to the satoshi, both numbers, against both published datasets. Amounts
arrive as decimal strings and stay decimal the whole way; a float would have
lost the last digits of those totals.

The fees and the coins, measured on 2026-12-27, all equal the published ones:

| Day | Fees | Median rate | Coins created | Coins spent |
|---|---|---|---|---|
| 2012-06-15 | 33.56188777 BTC | 193 sat/vB | 120,938 | 117,765 |
| 2017-12-22 | 1495.94647734 BTC | 1000 sat/vB | 1,051,050 | 761,980 |
| 2026-12-25 | 2.08057602 BTC | 0.176 sat/vB | 1,045,687 | 1,069,073 |

## What it does not own

Anything derived from the datasets. Nothing here imports from a layer above,
and the modelling stack stays out: no scikit-learn, scipy, joblib or
matplotlib. A change that wants one of those belongs on the other side of the
boundary.

pandas is a concession, and only at the surface: the published readers
return a DataFrame because that is the contract their callers already depend on.
The validation underneath is pandas-free, so the generator can check what it
writes without pulling anything in.

numpy, which pandas brings along anyway, is used in one place:
`balances_database.py` follows every address there has been, and as Python
objects they would not fit in memory.

## Install

```bash
# from the repository root, into the shared virtualenv
.venv/bin/pip install -e ./datagen
```

Editable, so the working tree is what runs. After that `from datagen.daily_price
import ...` resolves from any working directory.

The code lives in `src/`, while the import name stays `datagen`: `pyproject.toml`
maps the two with `package-dir`. Without that mapping the package would be
importable as `src`, which is generic enough to collide with another
subproject's, leaving two different things under one name on `sys.path` and
whichever comes first winning.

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

One more turns output scripts into addresses, and needs neither a node nor a
database:

```bash
python -m datagen.addresses 0014751e76e8199196d454941c45d1b3a323f1433bd6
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

## The modules

| Module | What it does | Tests |
|---|---|---|
| `paths.py` | every path this layer reads or writes, configured by environment | 25 |
| `validation.py` | the field checks and file mechanics the writers share | — |
| `databases.py` | read-only access, and the shared write and progress mechanics | 23 |
| `thermal_guard.py` | pauses the sync while the drive or the processor is too hot | 26 |
| `sync_progress.py` | what has been done, so a run can resume | 23 |
| `block_files.py` | which block files need parsing, and the progress through them, one file at a time or several | 25 |
| `block_database.py` | one block file into one database, with the coins each block spent | 25 |
| `chain_database.py` | every stored block with its parent and file, and which files still lack undo data | 13 |
| `main_chain.py` | which blocks are on the main chain, from the parent links | 30 |
| `shared_transactions.py` | gives a transaction held by two blocks to the one on the main chain | 8 |
| `amounts_database.py` | per-day output totals, aggregated across the databases | 21 |
| `tx_size_database.py` | per-day counts by value band | 32 |
| `fees_database.py` | per-day fees and the median fee rate | 25 |
| `coins_database.py` | how many coins each day created and spent | 11 |
| `coin_age_database.py` | how much bitcoin each day spent, by the day it was created, and how much it created | 14 |
| `spending_databases.py` | brings those three up to date together | 19 |
| `balances_database.py` | how many addresses hold how much, at the end of each day | 40 |
| `addresses.py` | an output's script into the address it pays to, or none | 23 |
| `daily_price.py` | the price dataset: read, and updated from the exchange | 71 |
| `daily_amounts.py` | the amounts dataset: read and published | 29 |
| `daily_tx_size.py` | the band dataset: read and published, and the band definitions | 36 |
| `daily_fees.py` | the fees dataset: read and published | 23 |
| `daily_coins.py` | the coins dataset: read and published | 19 |
| `daily_addresses.py` | the addresses dataset: read and published | 32 |
| `fixed_rules.py` | what the rules below share: a chance for each day, never rewritten | with the first rule |
| `daily_range_forecast.py` | the first rule: were the last two weeks wild or calm | 30 |
| `daily_range_forecast_2.py` | the second rule: how wild the last 1, 7 and 28 days were | 19 |
| `binance_candles.py` | the exchange conversation | 65 |
| `node_rpc.py` | the node conversation | 47 |
| `catalog.py` | the catalogue and a JSON Schema per dataset, computed from the published data | 42 |
| `catalog_page.py` | the catalogue stated as `viewer/catalog.html` | 12 |
| `structured_data.py` | the same datasets stated again in schema.org, for a reader that indexes | 15 |
| `pipeline.py`, `__main__.py` | the two phases in order: `python -m datagen` | 21 |

Three tools exist to check the generated data against something that did not
produce it, and are run by hand rather than by the pipeline:

| Module | Checks |
|---|---|
| `verify_databases.py` | the databases against the rules on money, and against the node | 29 |
| `node_main_chain.py` | the node's own main-chain hash list, to compare against the derived one | 41 |
| `tx_size_from_files.py` | the band counts rebuilt from the `.dat` files, with no database involved | 51 |
| `node_day.py` | one UTC day recomputed from the node, with no file and no database | 69 |

One invariant neither reader can check on its own is covered by a test: the
on-chain datasets are built from the same main chain, so they hold the same
days. That is what a truncated export breaks, and a per-file check cannot
see it.

## The range forecasts are fixed

`daily_range_forecast.json` and `daily_range_forecast_2.json` are the only
datasets that are worked out from another. They are published because a forecast
is worth something only if it was written down before the day it is about.

- **Nothing in a rule may change** while it is scored: not the lengths, not the
  chances or the weights, not the first scored day. A test holds them. A better
  idea is another dataset with a score of its own, which is how the second came
  about.
- **A chance in the files is never written again**, so do not delete one to
  "fetch it again". Git has it, and that is where to take it from.
- **A missing candle stops the run**, because a median of fewer days would be
  another rule.

`ROADMAP.md` has the rules, their rivals and the dates that decide, under 14.6 and
14.7.

## What the schema.org markup leaves out, and why

`structured_data.py` writes a `Dataset` block into each panel of the catalogue
page: the same dataset the panel describes in prose, said again in the one
vocabulary a search engine indexes datasets by. Every value is read out of the
catalogue, so the two cannot come apart.

Two properties that were planned are absent, and both absences are the point
rather than an omission. Two more were added once the records existed to point
at, and where they sit is the point there.

**The price series carries no `license`, nor do the forecasts made from it.**
Nobody here may relicense it, and `license` is read by a machine as a grant. A property saying
"NOASSERTION" does not exist; a property naming Binance's terms would read as
this project licensing the data under them. So the property is left off and the
exact wording of the terms is carried in `description` instead, where it is the
same sentence the prose, `llms.txt` and the front door all carry. A test fails
if a licence ever appears there.

**A distribution is offered for the live URL only.** The pinned URL is a shape
with `{commit}` in it rather than an address, and `contentUrl` is "the link for
the download" -- a template there is a download link that 404s. Nothing here
can fill it in, either: this runs before the commit it is about to be part of,
which is the same reason the sitemap states no `lastmod` from git.

**The DOI is stated of the catalogue, not of a dataset.** An `identifier` on
a `Dataset` says that the DOI identifies that dataset. This one does not: it
identifies a dated snapshot of the whole repository -- code, articles and all
the data files, the price series included -- so it sits on the `DataCatalog` the
datasets belong to, which is true and still leads a reader to the archive that
holds them. A reader wanting the exact bytes behind a figure has the pinned
URL, which is a better answer to that question anyway: the DOI names a day and
a commit names the bytes.

`sameAs` is the other direction and is stated per dataset, because the host
serving the copy serves a page for each one. A single link to the pair would
not say which of the two the block it sits in is about. The price series
carries none, for the reason it carries no `license`: this project publishes
it nowhere else because it may not, and the empty list in the catalogue is how
that is said rather than a missing key.

The markup was checked against the `Dataset` definition and Google's
documented property tables rather than against a validator: the validators are
browser tools with no interface a script may use, and the one way to run them
is to hand an outside service the page. Every property, every nested type,
both required fields, the description length, the ISO 8601 intervals and the
absolute URLs are checked offline by `test_structured_data.py` and by hand; the
Rich Results Test at <https://search.google.com/test/rich-results> is worth
running on the live URL once a change has landed, and that is a person's job.
