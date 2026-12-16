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
| 1.4 | Can **Markdown articles** be rendered in the browser **without a build step** (vendored library), with snapshot links and possibly a live chart inside the text? | DONE | Yes, and the chart inside the text was the easy part. `marked` 18.4.1 (MIT, no dependencies, 59 kB) is vendored beside ECharts; it was fetched from jsDelivr and unpkg and was byte-identical from both, which is the check worth repeating for anything else entering `viewer/lib/`. An article is a `.md` file fetched and rendered where it is read: 2,602 characters in, 3,322 of HTML out, 25–62 ms. Charts are fenced `chart` blocks holding JSON, replaced after rendering, and the stacked one buckets to its window so an article cannot reintroduce the 52,384-point version. Numbers are written as calls (`=share(0-0.001 BTC, 2017-08-17)`) and computed when the page is read; a call the datasets cannot answer prints the reason in the prose instead of a plausible figure. 15 of 15 resolved. Works on Pages as well as locally. Condition: the HTML is assigned with `innerHTML`, which is safe only while every article comes from the repository |
| 1.5 | Can a **presentation mode** (fixed size, no controls, step-by-step annotations) be recorded cleanly for video, **including vertical 9:16** for social media? | DONE | Yes, in 16:9. The stage is a fixed rectangle (1920×1080 or 1080×1920) scaled to the window with a CSS transform: layout is unaffected, so the chart is drawn at full stage resolution and scaled with everything else, and the composition is identical on any machine. Beats are states of one chart, stepped from the keyboard, typically 13–20 ms with one 51 ms outlier — well under what would show as a stall. Clean mode hides every control, which is why all of it has to work from the keyboard. Two conditions. **Vertical needs its own type scale**: with the unit set to a hundredth of the short side, a caption is 3.0% of frame height in 16:9 but 1.7% in 9:16 and an axis label 1.2%, against the ~4% a phone wants — a 16:9 composition in a vertical stage is not a vertical design. **Pixel-exact recording needs a window at least as large as the stage**; below that the capture is resampled (0.75× on a 1443px display) |
| 1.6 | Can **every number in an article be a test** (`node --test` computes it from the datasets and compares with the text)? | DONE | Yes, and the useful half was not the half the question asked about. A computed number cannot go stale, so testing *the number* proves little; what breaks when data is corrected is the **sentence around it**. So an article states what its prose leans on in a ```claims block — `share(0-0.001 BTC, 2026-12-12) > 50` — and a test checks those against the published datasets. A failure names the claim and says what the data says instead (`but 23.9% > 50`), so it points at the paragraph to reread rather than at a number to retype. `viewer/article-numbers.js` with 20 tests; a citation the datasets cannot answer is a failure too, not a blank. **Superseded on 2026-12-15**: an article's numbers now come from its own `results.json`, computed offline, and the test that checks them is pytest beside `analysis.py` rather than `node --test` beside the page. What the spike settled does not change -- the claim is what needs watching, not the figure -- only where the watching happens |
| 1.7 | Embedded video: YouTube iframe (third-party cookies, privacy) or a plain link? | DONE | Neither, quite: a facade. Measured on 2026-12-14, `www.youtube.com/embed/…` answers a plain GET with **six `Set-Cookie` headers** before anything is played, two of them lasting until June 2027 (`VISITOR_INFO1_LIVE`, `__Secure-ROLLOUT_TOKEN`). `www.youtube-nocookie.com/embed/…` sets **none** on load. Both are ~142 kB of HTML that then pulls from `apis.google.com`, `www.gstatic.com` and `ssl.gstatic.com`, so an iframe means contacting Google on page load whether or not the reader watches anything. Only the load was measured; what playback stores was not. The viewer sets no cookies and makes no third-party request today, and an embedded video should not be what changes that. So: a self-hosted poster image with a play button, and the `youtube-nocookie` iframe created only on click. Nothing leaves the reader's browser until they ask for the video, and the inline player survives. A plain link is the fallback if the facade proves fiddly |
| 1.8 | Publishing workflow: `python -m datagen` → commit → push → Pages; how long until the site shows the new data, and is a daily manual step acceptable? | DONE | About 20 seconds, when it works: three consecutive commits were published 19, 20 and 22 seconds after being committed, so a daily manual step is cheap. The caveat is the one that cost a day: on 2026-12-13 Pages served 29-hour-old files while every push landed. Build run #1 hung in `queued`, no later build was ever created, four commits never reached the site, and nothing reported a failure — a stale site is indistinguishable from a healthy one. Cleared by resetting the Pages source; publishing has been normal since. Two requirements follow: the publish step checks that the live site carries the expected commit, and the page shows the last day it actually holds |

## Phase 2 — Dashboard, first version

| # | Step | Status | Notes |
|---|---|---|---|
| 2.1 | URL state module: parse, defaults, serialize; tests for the round trip | DONE | `viewer/url-state.js`, pure and dependency-free, with 19 tests. Defaults are omitted on write, so the default view has an empty query; unknown parameters and unusable values are reported as issues and dropped rather than corrected (a reversed range drops both ends: as likely a typo as an inversion, and guessing hides it). 2026-12-13, `8c27db8` |
| 2.2 | Data loading module: the three datasets, the last incomplete day handled | DONE | In `data.js`, where the parsing already lives, rather than in a second module. A day is complete only once it is over, reckoned in UTC so a reader in Bucharest and one in Los Angeles are told the same last day; the newest row is otherwise a part-day that plots as a collapse at the right edge of every chart. A file reaching *past* today is a fault in the file, so it is dropped **and reported** rather than trimmed in silence. `coverage` gives each dataset's first day, last day and day count by scanning rather than trusting the order, and `through` is the earliest of the three last days — the day every chart can honestly be drawn to, which is what 1.8 said the page must be able to state. 11 tests |
| 2.3 | Three base charts: price, daily on-chain amounts, transaction value bands | DONE | `index.html` is now the dashboard; the 52-feature explorer moved to `explore.html` and keeps its own stylesheet. Tokens live in `tokens.css` so article pages can share them, and no hex appears anywhere else. Three charts on one time axis, connected with `echarts.connect`, price and amounts as log lines, bands as a stacked area. The page says the day it is drawn through, which 1.8 asked for |
| 2.3b | Level of detail for the stacked chart: bucket the bands to the window, aiming at one to two thousand buckets — monthly past about eight years, weekly from one to eight, daily under two. Counts are summed and divided once, so a band stays the share of its period's transactions | DONE | `viewer/buckets.js`, 13 tests. The stack holds **the window**, bucketed — not the history bucketed. Bucketing alone was not enough: at day detail all 6,548 days were back in the series, 52,392 points, which is the 193 ms chart 1.3 warned about. Corrected 2026-12-14 after Mihai read the point count off the subtitle. The first measurement missed it because the check sliced the rows and the code did not — a verification that does not run the code path proves nothing. Now: 1,728 points over the whole history, 3,208 over a year, 528 over a month |
| 2.4 | Synchronised period across all charts; zoom updates the URL | DONE | `viewer/periods.js` holds the arithmetic, with 11 tests: presets count back from the **last complete day**, not from today, because a reader asking for a year means the year the data has. A preset longer than the dataset selects what exists rather than a date before the first block. The three charts share one pinned axis, so the window is read back as a fraction of it — percentages, not `startValue`, which not every kind of zoom sets and which would have left the bands at the wrong detail after a drag. The URL is written with `replaceState` and debounced, so a drag does not rewrite the address bar on every frame nor fill the back button. The whole range is written as nothing, so the default view has a clean URL. A link that is not understood says so on the page |
| 2.5 | "Copy link" button producing the snapshot URL | DONE | Copy link copies `location.href`, which is already the snapshot URL because the zoom writes it. Clipboard access can be refused, so the button says `Copy failed` rather than appearing to do nothing |
| 2.6 | Layout configurable from the URL (which charts, order, log scale) | DONE | `charts=` chooses which and in what order — appending a panel that is already in its parent moves it, so reordering is the same operation as showing. The last remaining chart cannot be switched off: an empty dashboard is not a view, and the URL has no way to spell one. Toggling a chart back on returns it to its place rather than the end, so a toggle is not a quiet reorder. `scale=log|linear` was added to `url-state.js` (6 tests; log is the default, since price and amounts both span orders of magnitude) and applies only to the charts with a value axis — the bands are percentages of a whole. On linear, a day with no outputs is drawn rather than dropped |

## Phase 3 — Snapshots with pinned data

| # | Step | Status | Notes |
|---|---|---|---|
| 3.1 | `data=<commit>` parameter: load datasets from that commit | DONE | `data=<commit>` reads the datasets from that commit instead of from this site. jsDelivr first, `raw.githubusercontent` second — same bytes, and 1.1 measured jsDelivr four times faster cold — with the second tried only when the first refuses. Every host failing raises and is said on the page rather than drawn as an empty chart. A value that is not a commit (7–40 hex) is refused with a reason, because pinning to a typo would quietly show today's data under a link promising otherwise. Verified live: `849be5d` gives 3,405 price days to 2026-12-11, `0033626` gives 3,394 to 2026-11-29 |
| 3.2 | Banner "You are viewing data as of …; view with current data" | DONE | A rule in the accent colour, not the slab — the slab is the page's one key figure and a notice is not a figure. It names the commit, the day the data ends, the host that served it, and links out to the same view with current data by deleting one parameter |
| 3.3 | Snapshot link from the page includes the current data commit | DONE | The lookup, not the file: the page asks GitHub for the newest commit touching `datasets/` when the reader presses Copy link, and nothing leaves the browser before that — the same bargain as 1.7. The file was rejected because a file cannot name the commit that contains it: it would have had to name the previous one, and a link pinned to data older than the page is showing is worse than no link. Asked once per page and remembered; measured at 360–660 ms for 4.2 kB, `access-control-allow-origin: *`, cached 60 s by GitHub. Unauthenticated, so sixty questions an hour from one address, shared by everyone behind it. Copy link always pins, so a shared link shows the same numbers however long from now. Being refused is handled rather than hidden: the link still carries the period and the button says `Copied, not pinned`. Only a full 40-character sha is accepted — the short form is unique until it is not, and this link has to resolve years from now. `viewer/snapshot.js`, 7 tests, and 7 more through the page |

## Phase 4 — Articles and the pilot

The main line. An article asks one question, answers it offline in Python, and
publishes the results it was written from beside its text.

| # | Step | Status | Notes |
|---|---|---|---|
| 4.1 | Articles section: list page, article page, metadata (title, date, data commit, snapshot links, video) | DONE | An article is a Markdown file in `viewer/articles/` with a header between `---` rules, read in the browser because there is no build step to extract it. A header key the page does not know is a failure rather than something to ignore: a misspelt `tilte` would otherwise publish an untitled article. `articles/index.json` lists them, because a static host cannot be asked what is in a directory; it repeats the title and the date, and a test holds it to the files. The figures are computed from current data and the **links** are what carry the commit — the author writes `index.html?from=…&charts=bands` and the article's own `data:` is added to it, so nobody copies a sha into prose. The slug is checked before it becomes a path. The video is an id, never a URL, and nothing is fetched from Google until the reader presses play (1.7). `articles.js` and `theme.js` are new, `base.css` is what the three pages share, and the two page modules are tested by being mounted against stubs. 31 tests |
| 4.1b | Charts inside an article: a fenced `chart` block holding JSON, replaced after rendering | DONE | The block says which chart and over which days -- `{"chart": "bands", "from": "2017-08-17"}` -- and never an ECharts option: the builders moved out of `dashboard.js` into `plots.js`, so an article and the dashboard it links to draw the same chart from the same code and cannot come to disagree about it. A key the block does not know is a failure, as in an article's header, and so is a scale on the bands, which are shares of a whole and run nought to a hundred whatever is asked. A block that cannot be drawn prints the reason where the chart would have been rather than leaving a gap. The figure does not zoom and carries a link to the same window on the dashboard, pinned to the article's commit -- the figure is current data, the link is the data it was written against, which is 4.1's rule unchanged. The stack is bucketed to the window, so the article's own chart is 904 points over nine years rather than the 52,000 spike 1.3 measured. ECharts is fetched only by an article that has a chart in it. `plots.js` and `article-charts.js`, 25 tests |
| 4.2 | The `articles/` layer: one folder per story, a `draft` or `published` status in the header, and the existing article moved out of `viewer/` | DONE 2026-12-16 | Text and analysis belong together, so `articles/<slug>/` holds both, and the viewer reads `../articles/<slug>/article.md` exactly the way `data.js` reads `../datasets/` -- the same relative shape, which resolves under the Pages prefix as well as locally. The status lives in the header and `articles/index.json` is the published list, so a draft is simply not in it and there is nothing to filter at read time; one test checks both directions against the folders, and folders starting with `_` are not articles. `how-to-check-a-number` moved as a **draft**: it argues that every figure is computed in the browser, which 4.8 rewrites, so the list page is empty until the pilot is published. A draft is still reachable by its URL and says so in its byline. 275 tests |
| 4.3 | The article template, `articles/_template/`: `article.md`, `QUESTION.md`, a standalone `analysis.py` with its loader and writer blocks, pinned `requirements.txt`, and a test that reruns the analysis against the committed results | DONE 2026-12-16 | The question and the method are written down before the results are looked at, and a change of method afterwards is kept and dated; `QUESTION.md` says which of the two it is, because a note reconstructed from code that already exists is a weaker thing than one written first. The analysis imports no project code and reads the datasets over the network at the pinned commit, so an article published today still runs when the viewer has moved on; a copy with the placeholders still in it refuses to run. Checked end to end against the real data: 3,406 days to 2026-12-13, two runs byte-identical, the downloads cached under a gitignored `.cache/`. `articles/pytest.ini` is load-bearing -- two articles both have a `test_analysis.py`, and without `--import-mode=importlib` the second one dies in collection, which is a failure that would have arrived in the middle of 4.4 |
| 4.4 | Pilot, **"Are Bitcoin's daily returns random?"**: the question and the offline analysis, no page yet | DONE 2026-12-16 | Shape, extremes, direction, size and volatility, each a named library call. The answer is three answers: the distribution is nothing like normal (excess kurtosis 15.75, a fitted Student-t with 2.31 degrees of freedom, 20 days beyond four sd where a normal predicts 0.2); the direction is close to unpredictable (4 of 30 lags outside the band, Ljung-Box p of 0.007 at ten lags, no lag past 0.045); and the size is strongly predictable (30 of 30 lags outside, p of 3e-134), with 30-day volatility running from 17% to 212% annualised. Every figure the withdrawn browser work reported came back identical, including the four lags it flagged -- the band definitions differ but the crossings do not, because Bartlett's widening is small where the crossings are |
| 4.5 | The article page: the text, the charts drawn from `results.json`, collapsible snippets of the analysis's own functions, and a snapshot link to the dashboard | TODO | Needs the chart kinds a distribution wants -- a histogram against a normal curve, an autocorrelation plot -- which 4.1b's `chart` block does not have |
| 4.6 | Review of the pilot against its results, by someone who did not write the analysis | TODO | |
| 4.7 | Publish the pilot | TODO | |
| 4.8 | Rewrite `how-to-check-a-number` for the offline method: numbers from `results.json`, checked by tests, the script shown in collapsible snippets | TODO | The republished version opens with a dated note -- the first version (2026-12-15) described computing every figure in the browser, the method changed on 2026-12-16, and why. The first version stays in git history rather than being edited into agreement |
| 4.9 | Remove the live-citation mechanism once nothing uses it | TODO | The `=call()` citations and the `claims` block are kept while the draft of 4.8 still uses them, and go in their own commit afterwards, not before |
| 4.10 | Article and statistics skills, written from what the pilot taught us | TODO | Structure of an article; statistical pitfalls (spurious correlation of trending series, multiple testing, look-ahead, log vs simple returns). Was 4.4 before the 2026-12-15 change of direction |

## Phase 5 — Video

| # | Step | Status | Notes |
|---|---|---|---|
| 5.1 | Presentation mode for an article | TODO | From 1.5. The stage, the beats and the keyboard work. What 1.5 did not settle: a separate type scale for 9:16, probably a shorter chart showing fewer years, and whether a vertical cut is a different edit of the same article rather than the same frames rotated |
| 5.2 | First video, from the pilot article, linking back to it | TODO | From 1.7: the page carries a self-hosted poster, not a thumbnail from `i.ytimg.com`, and builds the `youtube-nocookie` iframe on click |

## Phase 6 — Transformations in the browser

Parked on 2026-12-15. The browser computes what it draws from the published
datasets, and nothing more; the statistics behind an article are Python's.

| # | Step | Status | Notes |
|---|---|---|---|
| 6.1 | Library of pure, tested transformations (returns, log returns, moving averages, shares of bands, rolling statistics) | PARKED | Returns after articles have proven the project. Option to evaluate then: Pyodide (real scipy in the browser) vs a small JS set checked against pandas. Started on 2026-12-15 and withdrawn the same day, unpublished: the statistics an article needs are computed offline in Python instead |
| 6.2 | Transformations selectable in the UI and stored in the URL (e.g. `t=logret,ma:30`) | PARKED | Returns after articles have proven the project. Option to evaluate then: Pyodide (real scipy in the browser) vs a small JS set checked against pandas |

## Phase 7 — The old explorations become draft articles

Runs beside Phase 4 rather than after it. Each item moves as it is, into a
draft: a draft may be incomplete or not runnable, and making the code run again
is the job of whoever picks it up. One commit per item, in this order.

| # | Step | Status | Notes |
|---|---|---|---|
| 7.1 | Inventory of `trials/` and `strategies/`: what each answers, reads, writes, and whether it fits the article shape | TODO | A report rather than a commit: it changes nothing, and it is what the order below was chosen from |
| 7.2 | `regime_hmm` to a draft article | TODO | The code goes to `articles/<slug>/archive/` unchanged, with no `analysis.py` and no results. Its finding is already known and goes in the body: the labels are unearned, because the model was fitted on the whole series including the future. 641 lines of hand-written HMM, listed and not rewritten |
| 7.3 | `hazard_calibrated` to a draft article | TODO | |
| 7.4 | `exposure` to a draft article | TODO | |
| 7.5 | The candlestick similarity search to a draft article | TODO | Stays a working tool inside the draft; the question is open until a window is pinned. The `cwd: strategies` button in `simple-runner.yml` moves with it |
| 7.6 | Remove `trials/` and `strategies/`, and their mentions | TODO | |

## Later / ideas (not planned yet)

| Idea | Status | Notes |
|---|---|---|
| Addresses from `pub_key` (type + hash, not text) | PARKED | Balances also need inputs |
| Spent outputs from `rev*.dat`: fees, coin age, volume without change | PARKED | Avoids the huge inputs-to-outputs join |
| crawl detects a block file cut mid-block (check `fread`) | PARKED | Known limitation, documented in `testkit/` |
| crawl writes SQLite directly (binary, no SQL text) | PARKED | Most of the load time |
| Romanian translation of articles | PARKED | |
| Reaching a draft from the site: the index carries every article with its status, and `articles.html?drafts=1` shows the unpublished ones | IDEA | Considered on 2026-12-16 and deliberately not done. A static host cannot list a directory, so the index is the only place the site learns an article exists, and it holds the published ones by design -- which leaves a draft reachable only at `article.html?a=<slug>`. That is accepted for now: the cost is two bookmarks. Reconsider if the Phase 7 drafts make it tedious |
| The width of a figure in an article | IDEA | It sits in the 66ch reading column, so the eight-band legend scrolls rather than fitting. Good enough for now (2026-12-15); the alternative the design rules allow is breaking out to the page width, which needs a width that does not use `vw` if it is not to add a scrollbar |
| Article: the transactions got small — the 0-0.001 BTC band went from 2.5% of transactions on 2017-08-17 to 59.7% on 2026-12-12, while the price went from $4,285 to $47,625 | IDEA | Found while writing the 1.4 spike. A share moves because its numerator or its denominator moved, and saying which needs the amounts series beside the bands |

## Decisions

Record decisions here with the date, so the reasoning is not lost.

| Date | Decision |
|---|---|
| 2026-12-13 | Articles in English. Every article and video links to snapshots of the charts. |
| 2026-12-13 | Spikes before building; riskiest assumption first. |
| 2026-12-14 | Video is embedded as a facade: a self-hosted poster, and the `youtube-nocookie` iframe only after a click. The viewer contacts nobody the reader did not ask it to contact, and a page that quietly sets six cookies is not what a site about checkable numbers should be. |
| 2026-12-13 | The stacked bands chart never holds all 6,500 days. It is bucketed to the window, because its cost follows the points the series holds and not the points on screen (1.3). Lines keep every day. |
| 2026-12-13 | The URL is the whole view state and the only place it lives. Written with `replaceState`, never `pushState`. Unusable values are dropped and reported, never silently corrected. |
| 2026-12-13 | Visual direction B "Report": Manrope, light grey page with white panels, one yellow key figure (`#ffd84a`), slate charts. Later pages (analyses, articles) reuse it. Rules live in `.claude/skills/viewer-design/`. |
| 2026-12-14 | The viewer is served locally by `testkit/serve.py`, which is `http.server` plus `Cache-Control: no-store`. The stock server sends no validators at all, so a browser invents an expiry and a reload mixes edited modules with cached ones; three debugging rounds went to that before the server was suspected. |
| 2026-12-14 | A chart's points carry what its tooltip says about them. A tooltip that reads a table built beside the series goes stale the moment the series are redrawn, and the failure is silent: the tooltip simply stops appearing. |
| 2026-12-14 | `dashboard.js` is tested by mounting it against stubs (`tests/helpers/page.js`), not only through the modules under it. Every bug reported from the browser so far has been wiring -- which chart is told what, and when -- and none of it was reachable from a test of `buckets.js` or `url-state.js`. The stub models the two pieces of ECharts the wiring turns on: a replaced option loses its zoom, and a dispatched zoom echoes back as an event. |
| 2026-12-15 | A copied link is always pinned to the data it was copied from, and the commit is looked up when the reader asks for the link rather than written into the files at publish time. A figure in an article is checkable only against the data it was written from, so a link that quietly follows new data is a link that stops agreeing with the sentence around it. The page the reader is on stays live: pinning the address bar would raise the banner on a page nobody asked to pin. |
| 2026-12-15 | An article's figures are computed from current data; its links are pinned to the commit it was written against. The two are not in conflict: 1.6 settled that a computed figure cannot go stale while the sentence around it can, so the prose states what it leans on and a test watches those statements. A reader who wants to see what the author saw follows a link; a reader who wants to know whether it is still true reads the figure. |
| 2026-12-15 | A chart inside an article does not zoom, and the dashboard's chart does. The period in an article is part of the sentence beside it, chosen by the author; an inside zoom would also take the wheel from a reader who was only scrolling past. Moving the period is what the dashboard is for, and every figure links to it. |
| 2026-12-15 | Every page that draws a chart builds it with `plots.js`. An article that could spell its own ECharts option could draw something the dashboard behind its link does not, and the reader would have no way to tell which of the two was the data. |
| 2026-12-15 | Statistics are computed offline in Python (numpy/scipy/statsmodels), one standalone `analysis.py` per article; articles first, platform later. Hand-written statistics are the weakest link in the chain data -> transformation -> claim, and the project has to prove itself with stories before it grows into a platform. |
| 2026-12-16 | `articles/` is a layer between `datasets/` and the viewer; an article's text and its analysis share one folder. What separates the layers is when the code runs and what it is answerable for, not which language it is written in: offline code produces the evidence, and the viewer reads files and draws them without computing a claim. |
| 2026-12-16 | Trials, strategies and statistics are articles, with a status of `draft` or `published`. A failed or inconclusive exploration may be published: "we looked and found nothing" is a story, and keeping it only in a folder nobody lists is how the same dead end gets tried twice. |
| 2026-12-16 | A result that has to stay current is promoted into `datagen` as a dataset; articles stay frozen at the commit they were written against. A published article is a claim about a particular day, so a result that goes stale is the point rather than the hazard -- and a number that must be right today has no business being frozen beside prose. |
