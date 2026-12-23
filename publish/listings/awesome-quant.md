# awesome-quant

- **List:** <https://github.com/wilsonfreitas/awesome-quant>
- **Section:** `## Market Data & Data Sources`, at the top of the section,
  where its recent additions sit.
- **Rules:** `CONTRIBUTING.md` in that repository, which is long and
  enforced by two required workflows. Entries are parsed, so the format has
  to match exactly, and the pull request body has to carry an evidence block
  under the five headings below.
- **Checked 2026-12-22:** 497 merged pull requests, the most recent on
  2026-11-14. Searched for `BTC_pulse` and `btc-pulse` in the README:
  absent.

The section already carries dated, documented series of exactly this shape.
The tags name what produced the data and what it is, which is what that
list's tag cloud is for.

## The entry

```markdown
- [BTC_pulse](https://github.com/MihaiPopescu1985/BTC_pulse) - `Python` `C` `Data` - Daily Bitcoin on-chain series parsed from a full node's own block files: total output value and transaction counts by value band per UTC day since 2009, as CC0 JSON at stable URLs pinnable to a commit, with a documented catalogue and a DOI per release.
```

## The pull request

**Title:** `Add BTC_pulse to Market Data & Data Sources`

**Body:**

```markdown
Adds BTC_pulse to Market Data & Data Sources.

**Quant use case.** Daily Bitcoin chain activity rather than price: total
output value and transaction counts by value band, one row per UTC day from
2009-01-03 onward. It is for research that needs activity as a series of its
own -- regime work, activity against price, event studies around the
halvings -- without running and indexing a node first.

**Implementation and example.** The parser is in the repository and is what
produces the data: `crawler/` (C) reads a node's block files, `datagen/`
(Python) computes the daily series and writes the JSON. One fetch is the
whole example, no key and no signup:

    curl https://mihaipopescu1985.github.io/BTC_pulse/datasets/daily_amounts.json

which returns a JSON object mapping `YYYY-MM-DD` to that day's total output
value in BTC. Transaction counts by band are a parallel file. Every column,
the day boundary, the verification against a running node and the days that
look odd are documented in the catalogue:
https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html

Pinning a URL to a 40-character commit gives bytes that cannot change under
a result, which is the point of publishing it this way.

**Maintenance and support.** The datasets are regenerated and committed
hourly by a scheduled job in the repository, so the commit history is the
maintenance record. The code and the data each have test suites that run
offline. Solo project, maintainer @MihaiPopescu1985, support through GitHub
issues. Releases are archived with a DOI:
https://doi.org/10.5281/zenodo.25541212

**Dependencies and access.** No credentials, no signup, no rate limit beyond
the host's. The on-chain datasets are CC0-1.0 and the code is MIT. One
limitation stated plainly: the repository also publishes a daily price
series taken from Binance's public API, which is **not** covered by either
licence, grants no rights from this project, and is excluded from the
project's Hugging Face copy for that reason. The entry above offers the
on-chain series only.

**Affiliation and duplicates.** I am the maintainer. Searched the README and
the open and recently closed pull requests for `BTC_pulse`, `btc-pulse` and
`on-chain`: no existing entry and no pending duplicate.
```
