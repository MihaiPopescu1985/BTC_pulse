# listings

Entry text prepared for curated lists that other people maintain. Nothing
here is submitted from this repository, and nothing here is part of the site:
each file is a draft for one list, in that list's own format, for the
maintainer to open as a pull request there.

| file | list | section |
|---|---|---|
| `awesome-bitcoin.md` | `igorbarinov/awesome-bitcoin` | Blockchain dump |
| `awesome-quant.md` | `wilsonfreitas/awesome-quant` | Market Data & Data Sources |

## Why the text is committed rather than written when it is needed

Because it makes a claim about this project to somebody else's readers, and
the claims that matter are the ones 10.2 and 11.8 are about. A description
offering "CC0 Bitcoin data" on a list with thirty thousand stars is this
project licensing a price series it does not hold the rights to, published
somewhere it cannot be corrected by a commit here. So the text is a file,
and `viewer/tests/listings.test.js` holds it to the catalogue: the entry
links to an address this project actually publishes, and an entry that
mentions the price series at all has to carry the exact terms.

## Checking that a list is maintained, which is the first job

Stars and recent commits say nothing about whether a list takes
contributions, and the headline case proves it. **`awesomedata/awesome-public-datasets`
has 81,000 stars and commits every day, and has merged nothing since
2021-03-11.** Every recent commit is one account writing "Update README
sha:"; the oldest open pull requests are from 2016. It was the list this row
was written around, and there is no draft for it here: a pull request there
is not a slow route, it is a closed one.

So the test is the date of the last *merged* pull request, not the date of
the last commit:

```sh
gh api 'search/issues?q=repo:OWNER/NAME+is:pr+is:merged&sort=updated' \
  --jq '.items[0] | .closed_at, .title'
```

What that found on 2026-12-22, which is also why these two were chosen:

| list | stars | last merged PR | verdict |
|---|---|---|---|
| `awesomedata/awesome-public-datasets` | 81,142 | 2021-03-11 | not taking contributions |
| `jdorfman/awesome-json-datasets` | 3,630 | 2026-03-01 | archived, read-only |
| `public-apis/public-apis` | 505,937 | daily | alive, but lists APIs rather than datasets |
| `igorbarinov/awesome-bitcoin` | 1,357 | 2026-12-18 | drafted here |
| `wilsonfreitas/awesome-quant` | 31,647 | 2026-11-14 | drafted here |
| `CoinQuanta/awesome-crypto-api` | 124 | 2026-12-20 | one merged PR in its history |
| `nntaoli/awesome-cryptocurrency` | 176 | 2026-10-30 | two merged PRs, mostly another language |

## What is owed afterwards

An accepted entry is an address pointing here from a page this project does
not control, which is the thing 11.10 counts. Record the date it merged in
the roadmap row; nothing in the code changes.
