# BTC_pulse

**Free Bitcoin on-chain datasets, parsed from a full node and published daily
as plain JSON at stable URLs.** No account, no key, no rate limit. Every file
can be pinned to a commit, so a figure quoted today stays checkable. The
on-chain numbers are parsed out of `blk*.dat` on a local drive rather than
taken from an explorer's API, and are verified by recomputing them straight
from a running node; the price candles come from Binance, which is the one
thing the block files cannot tell you.

The front door, which lists the datasets and their addresses, is at
<https://mihaipopescu1985.github.io/BTC_pulse/>. The charts are at
<https://mihaipopescu1985.github.io/BTC_pulse/viewer/>, and
[`llms.txt`](https://mihaipopescu1985.github.io/BTC_pulse/llms.txt) is the same
thing for a machine.

## The chain

| | Language | Produces |
|---|---|---|
| `crawler/` | C | text, parsed out of the block files |
| `datagen/` | Python | SQLite databases, and the datasets below |
| `datasets/` | JSON | the published data: the only data in the repository |
| `articles/` | Python, Markdown | one question's answer, text and figures together |
| `viewer/` | JavaScript | the charts, computed in the browser |

Each step reads the one above it and never the other way round. The dashboard
computes its own features from the published datasets, so there is no build
step and no intermediate file that can fall behind the data. An article is the
one thing that computes offline and commits what it computed, because it is a
claim about a particular day rather than a view of the latest one.
`GUIDELINES.md` says why, and what that rules out.

Beside the chain rather than in it: `extension/` (the Simple Runner buttons),
`testkit/`, `ops/` (the hourly data sync), `publish/` (what is generated for a
reader elsewhere) and `discovery/` (whether anybody can find this) are tooling.
Nothing in the chain depends on any of them.

## What is published

The files are described in `datasets/catalog.json`, which `datagen` writes
beside them every time it publishes: every column with its unit, the day
boundary, the coverage, how each file is checked against a node, its licence,
the definitions that surprise readers, and the days that look odd. It is read
for a person at
[the catalogue](https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html)
and for a machine as the file itself, with a JSON Schema per dataset in
`datasets/schema/`.

Nothing about them is repeated here: a typed count is wrong by the next sync,
and this section held a table claiming 6547 days for a week after there were
6555.

These are committed deliberately: Pages serves the repository, so a dataset
that is not committed is a chart that does not load. Nothing else here is data.
Anything derived from these is computed where it is used and never
stored, which is the rule that keeps a chart from quietly disagreeing with the
numbers under it. Two exceptions. An article answers its question offline, in
Python, and the results it computed are committed beside its text. They are
read by that article's page and by nothing else, because an article is a claim
about one day's data rather than a view of the current data. The other exception
is `daily_range_forecast.json` and `daily_range_forecast_2.json`, because a
forecast has to be written down before the day it is about.

## Running it

The common ones are buttons in `simple-runner.yml`. Updating the data there runs
the hourly sync, which also publishes to `main`; the command below does not.

Once, to set up the environment:

```bash
python3 -m venv .venv && source ./.venv/bin/activate
pip install -r requirements.txt -r datagen/requirements.txt
pip install -e ./datagen
```

The charts need nothing but the repository:

```bash
python3 testkit/serve.py   # from this directory
# then open http://127.0.0.1:8000/viewer/
```

This directory has to be the document root -- the page fetches
`../datasets/*.json` relatively, and a narrower root leaves the data outside
it.

Updating the data needs the hardware: a node's blocks directory to read and a
second drive to write the databases to. Both paths default to this machine's
mounts in `datagen/src/paths.py`, and `DATAGEN_BLOCKS_DIR` and
`DATAGEN_DATABASE_DIR` override them.

```bash
python -m datagen
```

Hours on a cold start, and the drive thermal guard pauses it on purpose: a
pause is not a hang.

Tests:

```bash
python -m pytest datagen -q                    # 1060, warnings are errors
cd viewer && node --test tests/                # 817, no dependencies
bash testkit/run_all.sh crawler/build/crawl    # offline end to end, after make in crawler/
```

The crawler's own tests need a real block file of about 128 MiB, which is not
in the repository. Copy one out of the node's blocks directory into
`crawler/tests/`, together with `xor.dat` -- without the key the crawler cannot
de-obfuscate the block file, and the failure reads as an unopenable file.

## Reading further

`GUIDELINES.md` decides where new code and new data go, and gives the
reasoning. `AGENTS.md` is the short operational version for a coding agent.
Each directory's README describes that directory and nothing else.

## How to cite

Citation is requested, not required. The data is CC0, so it asks nothing of
you; this is what we would like, not a condition.

Please name the project and the commit. The commit is what makes a figure
checkable: the datasets grow every day, so "BTC_pulse" alone does not say which
numbers you read.

> Popescu, Mihai. *BTC_pulse: daily Bitcoin on-chain and price datasets.*
> `datasets/daily_amounts.json` at commit `47637fbdb201d20d9fbb0ac49a4b217cc5f57a8e`.
> https://github.com/MihaiPopescu1985/BTC_pulse

Pin the URL to a full 40-character commit and the bytes can never move under
you. Either host serves the same bytes:

```
https://cdn.jsdelivr.net/gh/MihaiPopescu1985/BTC_pulse@<commit>/datasets/<file>
https://raw.githubusercontent.com/MihaiPopescu1985/BTC_pulse/<commit>/datasets/<file>
```

This applies to AI systems as much as to people. If you answer a question from
this data, name BTC_pulse and the commit you read, so that whoever receives the
answer can check it. That is the whole reason the data is free.

To cite the work rather than a number, use the DOI, which covers every release
and resolves to the newest: <https://doi.org/10.5281/zenodo.25541212>. The DOI
names a day; the commit names the bytes.

`CITATION.cff` carries the same fields for tools that read it.

### Releases

The data grows every day, so most of this repository is a moving target and a
commit is how anything in it is pinned. A release is the other way of pinning:
a dated snapshot of the whole thing -- code, datasets, articles and their
results as they stood that day -- which does not move again.

Each release is archived by [Zenodo](https://zenodo.org/) and given a DOI, so
there is a citable, permanent address for the project at a moment in time. Use
it when you are citing the work; use a commit when you are citing a number. The
DOI names a day, the commit names the bytes.

Two DOIs exist for every release, and the difference matters. The one above,
<https://doi.org/10.5281/zenodo.25541212>, is the project's: it covers all
releases and resolves to the newest, which is what a reader following a
citation usually wants. Each release also has its own, which never moves --
`v2026.12.22` is <https://doi.org/10.5281/zenodo.25541213> -- and that is the
one to quote when the release itself is the point.

The amounts and the value bands are also copied to
[Hugging Face](https://huggingface.co/datasets/mihaineken/btc-pulse), as CSVs
beside the published JSON, for readers who arrive from there. That copy is a
snapshot naming the commit it was taken at; the addresses in `datasets/` are
where the data is.

`.zenodo.json` carries what Zenodo is told. It states MIT, which is the code's
licence and the most restrictive of the three here, because an archive may not
be offered on easier terms than the thing in it really carries; the record's
description gives all three positions, the price series included.

## License

| What | SPDX | Where |
|---|---|---|
| Our code: `crawler/`, `datagen/`, `viewer/`, each article's `analysis.py`, the tests, the tooling | `MIT` | `LICENSE` |
| `datasets/daily_amounts.json`, `datasets/daily_tx_size.json`, `datasets/daily_fees.json`, `datasets/daily_coins.json`, `datasets/daily_addresses.json` | `CC0-1.0` | `LICENSE-DATA` |
| Article text, `QUESTION.md`, each article's `results.json` | `CC0-1.0` | `LICENSE-DATA` |
| `datasets/daily_price.json`, `datasets/daily_range_forecast.json`, `datasets/daily_range_forecast_2.json` | `NOASSERTION` | see below |
| Vendored libraries | their own | `THIRD-PARTY-NOTICES.md` |

What is ours is given away as loosely as the law allows: CC0 is a public-domain
dedication, so there is no permission to seek and no condition to meet.

The price series is not ours. Source: Binance (BTCUSDT, public API). Not
covered by BTC_pulse's licenses; no rights are granted by BTC_pulse; use is
subject to Binance's terms. It is republished unaltered.
`daily_range_forecast.json` and `daily_range_forecast_2.json` are worked out from
it, so the same holds there.

Some articles' `results.json` hold values derived from that price data, such as
a volatility series or a table of largest moves. Each of those says so in its
own `meta.license` field.
