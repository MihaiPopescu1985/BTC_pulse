# discovery

Whether anybody can find this project, measured rather than assumed.

Phase 10 made the published files sufficient on their own: an agent given the
site URL answers real questions from `catalog.json`, `llms.txt` and an
article's `results.json`, without opening a Python file. Phase 11 was about the
other half, which that work could not touch -- being found at all. Every row of
it was an act of faith, because indexing is somebody else's decision taken on
somebody else's schedule, and nothing here can make it happen or watch it
happening.

So this folder is the row that checks. It holds no code and nothing is
generated into it. It is a record of measurements, taken by hand, dated, and
repeated about monthly, so that the question "did any of Phase 11 work?" has an
answer that is read rather than guessed.

**It lives at the top level and not in `ops/` or `publish/` because of when it
runs.** `ops/` is tooling that runs unattended; `publish/` holds programs that
prepare something for a reader elsewhere. This is neither: a person or an agent
sits down about once a month and looks. It is also not a row in `ROADMAP.md`,
which is where 10.1 and 10.7 recorded their spikes, and the reason is that a
roadmap row closes. This measurement does not: it outlives Phase 11, and the
whole value of it is the series, not any one reading.

## No tracking, and that does not change

The site sets no cookies and makes no third-party requests. Nothing here is
analytics, and nothing proposed in this folder may become analytics.

That is a real cost and it is worth naming, because it is why this file is
short on numbers. We cannot see visitors. Every measure below is either a count
somebody else publishes about us, or a question we ask a search engine from
outside, the way a stranger would. There is no row here for "how many people
read the article", and there is not going to be one.

## What is measured

| Measure | Where it is read | Who can read it |
|---|---|---|
| Name-only searches | run from outside, nine fixed queries | anybody |
| Search Console impressions | Google Search Console | the maintainer, once registered |
| Bing impressions | Bing Webmaster Tools | the maintainer, once registered |
| GitHub traffic | the repository's Insights → Traffic page | the maintainer only |
| Hugging Face downloads | `https://huggingface.co/api/datasets/mihaineken/btc-pulse` | anybody |
| Zenodo views | `https://zenodo.org/api/records/25541213` | anybody |

Four of the six are public and two are not, which is the shape to keep in mind
when reading a run below: a line saying `not registered` is a measurement that
was not taken, and it has to stay distinguishable from a measurement that was
taken and came back nought. A run records every one of the six, with a number
or with the reason there is no number.

GitHub's traffic page is the only measure here that nothing outside the
maintainer's session can reach, including an agent working in this repository.
The public counters -- stars, forks, watchers -- are readable by anybody and are
recorded in a run's prose, but they are not traffic and should not be read as
a proxy for it.

## The nine queries

Configuration C of the agent spike gave a fresh agent the project's name and
nothing else. What it measured, and what is repeated here, is whether a search
on that name reaches us.

1. `BTC_pulse`
2. `"BTC_pulse"`
3. `"BTC Pulse" bitcoin`
4. `BTC_pulse github`
5. `BTC_pulse bitcoin dataset JSON`
6. `BTC_pulse daily bitcoin on-chain data`
7. `MihaiPopescu1985 BTC_pulse`
8. `BTC_pulse catalog daily_amounts daily_tx_size`
9. `BTC_pulse bitcoin data free no account`

**The list is frozen.** A run that searches different words measures a
different thing, and the series stops meaning anything. Changing a query is
starting a new list with a new baseline, not editing this one.

**10.7's nine queries are not these nine.** That spike recorded the count and
the outcome -- nine queries, nothing found, one engine answering that it
"couldn't find any source for a project called BTC_pulse" -- but not the
strings it used. So the earlier reading is comparable with this one at the
level of the count and the verdict, and not query by query. Writing the
strings down is most of what this folder adds, and the omission is recorded
rather than papered over: it is the reason the baseline below is dated
2026-12-23 and not backdated to 10.7.

A run is counted by how many of the nine returned a page under
`/BTC_pulse/`. A result pointing at `/bitcoin-charts/` is counted separately,
because it is the retired site and reaching it is not the same as being found.

## Runs

### 2026-12-23 — the baseline

| Measure | Value |
|---|---|
| Name-only searches | 0 of 9 |
| Search Console impressions | not registered |
| Bing impressions | not registered |
| GitHub traffic | not read -- maintainer only |
| Hugging Face downloads | 0 |
| Zenodo views | 0 |

**Not one of the nine returned a page under `/BTC_pulse/`.** Five of the nine
returned the retired `bitcoin-charts` site instead: `/safe` for queries 1, 2
and 4, the site root for query 4, the 2026-02-05 post for query 3, and the
2024-01-15 "welcome to btc pulse" post for queries 3 and 7 -- where it was the
top result and the engine named it as the match. Queries 5, 6, 8 and 9 returned
nothing of ours at all.

So the finding of 10.7 stands unchanged three days after the phase that was
meant to fix it: **a dead predecessor is still the only search route into this
project.** What has changed is where that route leads. In 10.7 those pages
returned 404 with a redirect body; 11.1 fixed them, and `/bitcoin-charts/safe`
now carries both a meta refresh and a `rel="canonical"` to
`https://mihaipopescu1985.github.io/BTC_pulse/`. The door was already the only
one; it now opens.

**Two probes beyond the nine.** `site:mihaipopescu1985.github.io` returned no
page from that host at all, the engine remarking that the site may not be
indexed -- which is the sharpest statement of the position available. And
`huggingface mihaineken btc-pulse dataset` did not find the copy uploaded the
previous day, which is expected rather than interesting and is recorded so that
the first run where it does find it has something to be a change from.

**Nothing at our end explains the absence, and that was checked rather than
assumed.** `robots.txt` answers 200 at the host root and allows everything;
the sitemap answers 200 and lists five URLs, each of which answers 200; the
front door, the catalogue page and `llms.txt` all serve. The repository
description names Bitcoin data, plain JSON, a catalogue and schemas, it carries
ten topics, and its homepage field points at the Pages site. Every lever this
repository has is already pulled. What is left is time, and the two
submissions only the maintainer can make.

**What the two records answered with.** The Zenodo address above returns
concept DOI `10.5281/zenodo.25541212`, which is the archive the catalogue and
`CITATION.cff` name; the version record it resolves to is 25541213. The
distinction is the point of reading it: the concept DOI covers every release
and is what a run must confirm it is looking at, because a version id is the
one part of that address that moves on its own. Hugging Face answered with
`mihaineken/btc-pulse`, public, `cc0-1.0`, 8 files.

Public counters on the day: 1 star, 0 forks, 0 watchers, 0 Hugging Face likes.
The Hugging Face dataset was created 2026-12-22 and the Zenodo record
2026-12-22, so both zeroes are one day old and measure nothing yet.

**Registered later the same day, after this baseline was taken.** Google
Search Console was verified on 2026-12-23 for the URL-prefix property
`https://mihaipopescu1985.github.io/`, by HTML file at the host root -- a
Domain property is impossible here, since it verifies by DNS record and
`github.io` is GitHub's domain, not ours. The sitemap was submitted the same
day and sat at "Couldn't fetch" with an empty last-read date, which is the
console's wording for not yet attempted rather than attempted and failed; the
file answers 200 as `application/xml` to an ordinary client and to a Googlebot
user-agent, with no redirect, and `robots.txt` allows everything and declares
it. So the two Search Console lines above read `not registered` because that
was true when the measurement was taken, and the clock they will be read
against starts on 2026-12-23. The console does not backfill: nothing before
that date exists for it to show, whatever happens later.

**A finding this row was not looking for: the name is crowded.** The nine
queries surfaced at least six unrelated things called some arrangement of the
same two words -- a PULSE/BTC token with price pages in a dozen languages, a
"Bitcoin Pulse" signal actor on Apify, a "BTC Network Pulse" actor beside it, a
"BTC Pulse API" on Vercel, a "Crypto-Pulse" Space on Hugging Face, and a paid
"Bitcoin Pulse" research report on Substack. Several outrank anything of ours
and two did not exist when 10.9 last looked. This is not a thing to fix and no
row proposes renaming the project, but it sets a floor on what the name alone
can ever do, and it is the reason the measures above are not all searches.

## What would count as a change

A run is worth reading closely when any of these first happens: one of the nine
returns a page under `/BTC_pulse/`; the `site:` probe returns anything at all;
Search Console or Bing reports a first impression; or a Hugging Face or Zenodo
counter leaves nought. Until one of them does, a run is a line in the table and
one sentence, and repeating the whole of the baseline's prose is not wanted.

The next run is due about 2027-01-23.
