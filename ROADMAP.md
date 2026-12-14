# Roadmap

Where BTC_pulse is going and in what order. The plan changes as we learn: add
steps when they appear, mark what is finished, and record dead ends with the
reason, so the same idea is not tried twice.

## Where we are going

Statistics on Bitcoin data, on-chain and price: are these series random, what
correlates with what, what a trend is and whether there is one, what each
characteristic means. Results are published as **articles in English** and as
**videos** on social media, and every number shown in an article or a video can
be **checked on live charts** of the published datasets.

## How we work

- **Riskiest first.** An assumption that would change the plan if it failed is
  tested before anything is built on it.
- **One spike, one question.** A spike is a small demo that answers a single
  question with *works*, *does not work*, or *works under conditions*. Its
  answer goes into the step below; the demo code is deleted or promoted, never
  left half-used.
- **Small steps, one functionality per commit**, as `AGENTS.md` says.

## Status

| Mark | Meaning |
|---|---|
| `TODO` | not started |
| `WIP` | in progress |
| `DONE` | finished; add the date and the commit |
| `DEAD END` | cannot or should not be done; write why |
| `PARKED` | possible, deliberately not now |

---

## Phase 0 — Before building

| # | Step | Status | Notes |
|---|---|---|---|
| 0.1 | Migration to `crawler` → `datagen` → `datasets` → `viewer` | DONE | |
| 0.2 | Find why `daily_amounts.json` has 6547 days and `daily_tx_size.json` 6548; make the two agree on the last day | DONE | They never disagreed. `daily_tx_size.json` is rows, not records: the first row is the band header, so 6548 rows are 6547 days. Both cover 2009-01-03..2026-12-11, over the same set of days, and match the node on checked days. README.md said 6548 from that same miscount; corrected |
| 0.3 | Choose the visual direction | DONE | Three mockups on real data (Paper, Report, Night desk); chose B "Report" |
| 0.4 | Write the design skill (`.claude/skills/viewer-design/`): layout, spacing, type scale, colors in light and dark, chart conventions (UTC dates, BTC units, log scale, one color per series everywhere) | DONE | Direction B. Revise after the first real pages |

## Phase 1 — Spikes (test the assumptions)

Ordered by risk. Each answers one question.

| # | Question | Status | Answer |
|---|---|---|---|
| 1.1 | Can the browser load a dataset **from a specific git commit** (raw.githubusercontent.com, jsDelivr), with CORS allowed, fast enough, from GitHub Pages? | DONE | Yes, on both hosts, and the fallback is not needed. 5/5 sources loaded cross-origin; the two commits disagree about the last day exactly as they should (`849be5d` → 3405 days to 2026-12-12, `0033626` → 3394 days to 2026-12-01), which is what proves the commit in the URL decides the data. Cold reads of the 600 kB price file: jsDelivr 47–154 ms, raw.githubusercontent 553–570 ms; repeats 11–37 ms. Slowest path 570 ms, well inside what a chart can wait for. Both send `access-control-allow-origin: *`, so the origin does not matter. Prefer jsDelivr, fall back to raw |
| 1.2 | Does the **URL survive GitHub Pages** as the full view state (`/viewer/?from=…&to=…&charts=…`), including the redirect from `/viewer` to `/viewer/`? Does a state → URL → state round trip hold? | DONE | Yes, both halves. `/viewer?from=…&to=…` answers **301** to `/viewer/?from=…&to=…` with the query intact, so a link without the trailing slash still carries its view. The round trip holds against the address bar itself (not against our own object) for the default view, each period preset, and every chart subset. Written with `history.replaceState`, so dragging a zoom does not fill the back button. Module and tests promoted to `viewer/url-state.js` (2.1); spike deleted |
| 1.3 | Can **several ECharts charts with ~6,500 points** each stay smooth, with **zoom synchronised** across them, on the laptop and on a phone? | DONE | Works under one condition: the stacked chart must hold roughly 7,500 points, not 52,384. Lines are free — price and amounts together, 9,953 points, cost about 11 ms a zoom step. The eight value bands at daily detail cost 193 ms a step, which is 5 frames a second. `filterMode: 'filter'` only took it to 159: at a one-month window, with 240 points on screen, a step still cost 102 ms, so the cost is in the points the series holds, not the ones drawn. Bucketing the bands to weekly (7,496 points) took it to 33 ms, which is the floor of the measurement rather than of the chart — two animation frames on a 60 Hz screen *is* 33 ms. Monthly (1,728) was no faster in the median and only steadier at the worst frame. Measured at 1443px, 8 cores; not yet on a phone |
| 1.4 | Can **Markdown articles** be rendered in the browser **without a build step** (vendored library), with snapshot links and possibly a live chart inside the text? | TODO | |
| 1.5 | Can a **presentation mode** (fixed size, no controls, step-by-step annotations) be recorded cleanly for video, **including vertical 9:16** for social media? | TODO | Social video is mostly vertical; decide early |
| 1.6 | Can **every number in an article be a test** (`node --test` computes it from the datasets and compares with the text)? | TODO | Tells you when a data correction changes an article |
| 1.7 | Embedded video: YouTube iframe (third-party cookies, privacy) or a plain link? | TODO | |
| 1.8 | Publishing workflow: `python -m datagen` → commit → push → Pages; how long until the site shows the new data, and is a daily manual step acceptable? | WIP | The step itself is quick, but publishing is not dependable. On 2026-12-13 Pages served 29-hour-old files while every push landed: build run #1 hung in `queued` and no later build was ever created, so four commits never reached the site and nothing anywhere reported a failure. Forcing a rebuild then failed in the `deploy` job (`build` succeeded, artifact uploaded). Unresolved, deliberately parked. Two lessons already: the publish step needs a check that the live site carries the expected commit, and the page must show the last day it actually holds — for 29 hours a stale site looked perfectly healthy |

## Phase 2 — Dashboard, first version

| # | Step | Status | Notes |
|---|---|---|---|
| 2.1 | URL state module: parse, defaults, serialize; tests for the round trip | DONE | `viewer/url-state.js`, pure and dependency-free, with 19 tests. Defaults are omitted on write, so the default view has an empty query; unknown parameters and unusable values are reported as issues and dropped rather than corrected (a reversed range drops both ends: as likely a typo as an inversion, and guessing hides it). 2026-12-13, `8c27db8` |
| 2.2 | Data loading module: the three datasets, the last incomplete day handled | TODO | |
| 2.3 | Three base charts: price, daily on-chain amounts, transaction value bands | TODO | Built with the design skill (0.4) |
| 2.3b | Level of detail for the stacked chart: bucket the bands to the window, aiming at one to two thousand buckets — monthly past about eight years, weekly from one to eight, daily under two. Counts are summed and divided once, so a band stays the share of its period's transactions | TODO | From 1.3; without it the bands chart is unusable |
| 2.4 | Synchronised period across all charts; zoom updates the URL | TODO | From 1.3 |
| 2.5 | "Copy link" button producing the snapshot URL | TODO | |
| 2.6 | Layout configurable from the URL (which charts, order, log scale) | TODO | |

## Phase 3 — Snapshots with pinned data

| # | Step | Status | Notes |
|---|---|---|---|
| 3.1 | `data=<commit>` parameter: load datasets from that commit | TODO | Depends on 1.1 |
| 3.2 | Banner "You are viewing data as of …; view with current data" | TODO | |
| 3.3 | Snapshot link from the page includes the current data commit | TODO | |

## Phase 4 — Articles and the pilot

| # | Step | Status | Notes |
|---|---|---|---|
| 4.1 | Articles section: list page, article page, metadata (title, date, data commit, snapshot links, video) | TODO | From 1.4 |
| 4.2 | Pilot article: **"Are Bitcoin's daily returns random?"** (distribution vs normal, fat tails, autocorrelation, volatility clustering) | TODO | First real use of everything above |
| 4.3 | Tests for every number in the pilot article | TODO | From 1.6 |
| 4.4 | Article and statistics skills, written from what the pilot taught us | TODO | Structure of an article; statistical pitfalls (spurious correlation of trending series, multiple testing, look-ahead, log vs simple returns) |

## Phase 5 — Video

| # | Step | Status | Notes |
|---|---|---|---|
| 5.1 | Presentation mode for an article | TODO | From 1.5 |
| 5.2 | First video, from the pilot article, linking back to it | TODO | |

## Phase 6 — Transformations in the browser

| # | Step | Status | Notes |
|---|---|---|---|
| 6.1 | Library of pure, tested transformations (returns, log returns, moving averages, shares of bands, rolling statistics) | TODO | Charts use a dataset → transformations → series → chart path from Phase 2, so this is an addition, not a rewrite |
| 6.2 | Transformations selectable in the UI and stored in the URL (e.g. `t=logret,ma:30`) | TODO | |

## Later / ideas (not planned yet)

| Idea | Status | Notes |
|---|---|---|
| Addresses from `pub_key` (type + hash, not text) | PARKED | Balances also need inputs |
| Spent outputs from `rev*.dat`: fees, coin age, volume without change | PARKED | Avoids the huge inputs-to-outputs join |
| crawl detects a block file cut mid-block (check `fread`) | PARKED | Known limitation, documented in `testkit/` |
| crawl writes SQLite directly (binary, no SQL text) | PARKED | Most of the load time |
| Romanian translation of articles | PARKED | |

## Decisions

Record decisions here with the date, so the reasoning is not lost.

| Date | Decision |
|---|---|
| 2026-12-13 | Articles in English. Every article and video links to snapshots of the charts. |
| 2026-12-13 | Spikes before building; riskiest assumption first. |
| 2026-12-13 | The stacked bands chart never holds all 6,500 days. It is bucketed to the window, because its cost follows the points the series holds and not the points on screen (1.3). Lines keep every day. |
| 2026-12-13 | The URL is the whole view state and the only place it lives. Written with `replaceState`, never `pushState`. Unusable values are dropped and reported, never silently corrected. |
| 2026-12-13 | Visual direction B "Report": Manrope, light grey page with white panels, one yellow key figure (`#ffd84a`), slate charts. Later pages (analyses, articles) reuse it. Rules live in `.claude/skills/viewer-design/`. |
