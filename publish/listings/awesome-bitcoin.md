# awesome-bitcoin

- **List:** <https://github.com/igorbarinov/awesome-bitcoin>
- **Section:** `## Blockchain dump`, appended at the end, where its recent
  additions sit.
- **Rules:** `CONTRIBUTING.md` in that repository. One pull request per
  suggestion, the format below, a short description ending with a full stop.
- **Checked 2026-12-22:** 130 merged pull requests, four of them on
  2026-12-18. Searched for `BTC_pulse` and `btc-pulse` in the README: absent.

The section lists tools that turn a node's block files into data, which is
what this project does before it publishes anything. The link is the
repository rather than the site, because that is what the section's other
entries link to and because the tool is the thing being listed.

## The entry

```markdown
* [BTC_pulse](https://github.com/MihaiPopescu1985/BTC_pulse) - Parses a full node's block files into daily on-chain datasets published as plain JSON at stable URLs: total output value and transaction counts by value band, per UTC day, back to 2009.
```

## The pull request

**Title:** `Add BTC_pulse to Blockchain dump`

**Body:**

```markdown
Adds BTC_pulse to the Blockchain dump section.

It parses a full node's own block files and publishes the result as daily
JSON at stable URLs, rather than stopping at the parser: total output value
and transaction counts by value band, one row per UTC day, from 2009 to
yesterday, regenerated and committed hourly.

- Repository: https://github.com/MihaiPopescu1985/BTC_pulse
- What every column means, the day boundary, and how each day is checked
  against a running node:
  https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html
- The on-chain datasets are CC0-1.0; the code is MIT. The repository also
  publishes a daily price series taken from Binance's public API, which is
  not covered by either licence and which I am not offering here.
```
