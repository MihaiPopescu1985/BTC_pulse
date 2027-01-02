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
| `MOVED` | was an idea or parked, now a planned step; say which |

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
| 1.6 | Can **every number in an article be a test** (`node --test` computes it from the datasets and compares with the text)? | DONE | Yes, and the useful half was not the half the question asked about. A computed number cannot go stale, so testing *the number* proves little; what breaks when data is corrected is the **sentence around it**. So an article states what its prose leans on in a ```claims block — `share(0-0.001 BTC, 2026-12-12) > 50` — and a test checks those against the published datasets. A failure names the claim and says what the data says instead (`but 23.9% > 50`), so it points at the paragraph to reread rather than at a number to retype. `viewer/article-numbers.js` with 20 tests; a citation the datasets cannot answer is a failure too, not a blank. **Superseded on 2026-12-15**: an article's numbers now come from its own `results.json`, computed offline, and the test that checks them is pytest beside `analysis.py` rather than `node --test` beside the page. What the spike settled does not change -- the claim is what needs watching, not the figure -- only where the watching happens. **Removed on 2026-12-17** at 4.9, once no article used it |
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
| 2.7 | The theme switch remembers, and knows what it is looking at | DONE 2026-12-17 | Reported from Firefox: the page came up dark, the button said "Dark", the first press changed the label and nothing else, the second press changed the colours, and moving to another page lost all of it. One cause for the first three -- with no `data-theme` on the document, `color-scheme: light dark` hands the decision to the system, so the missing attribute does not mean light, and the switch was reading the attribute alone. On a machine set to dark that made the first press turn on a mode that was already on. What is showing is now the attribute if one is forced and the system setting if not. The losing-it-on-navigation half is separate: the choice was deliberately kept nowhere, and a reader who picks a side means it for the site rather than for the page they were on, so it is kept in `localStorage` -- not a cookie, never leaves the browser, and no published article claimed otherwise. `theme-boot.js` applies it as a blocking script in the head, because a deferred module runs after the first paint and would show the wrong theme for a frame and then correct it; a test refuses `defer` or `type="module"` on it. A reader who has never pressed the button still follows the system, including when it changes while they read. Storage that throws in a privacy mode is not an error on every page load, and the switch still works for that page. 18 tests |
| 2.8 | The value bands are counts on a log axis, not shares of a whole | DONE 2026-12-17 | Reported with a screenshot: with only the two largest bands shown, both sat on the baseline and could not be read. Measured first -- the eight shares span 0.003% to 99.9%, so on a fixed 0-100% axis anything under about half a percent is the axis, which is where `1000+ BTC` lives for most of the record. Four variants were drawn on a scratch page from the real data and compared, and the choice was not the axis alone: the chart's question is each band's own progress, not what share it is of a whole, because for the same volume there is never enough bitcoin for the largest band to rival the smallest. That retires the stack as well as the percentage -- a stack renders a band as a thickness, and a small band's thickness is invisible however the axis is scaled. So: one line per band, counts per bucket, and the `scale` control the other two charts already had, which the button had been explicitly skipping for the bands. Log by default, as it already was site-wide. The counts span 7.2 decades and every band is legible; `1000+ BTC` runs 1 to 38,462 with no gaps at all. A log axis has no zero, so a bucket where a band saw nothing is left blank rather than drawn on the axis, and the line is not connected across it -- a band that saw nothing for a year did not quietly carry on. The period is now part of the measure, so the subtitle names it and zooming moves every line down together. The tooltip is the date, the band and the count, and nothing else: a share shown beside a count is a second measure the axis does not draw, and two numbers a row disagreeing about which is the big one is what made it hard to read. `bandShares` went with it, having no caller left. The published explainer draws this chart and survives: it uses it only as an example of a live chart, says "that one will look different next month", and describes the dataset as counts in the first place. 379 tests |
| 2.9 | The article and list pages fill the page, like the dashboard | DONE 2026-12-17 | Reported twice. Centring the 66ch column first was not enough -- it removed the left-alignment and left the same narrow strip, now in the middle -- so the measure went instead: moving between the dashboard and an article should not change how wide the site is. Two things were wrong underneath. The video was `max-width: 1240px` while the prose was 66ch, which put a full-width block above a half-width article. And the measure was written on each block, which cannot be centred or widened coherently, because `ch` resolves against the font size of the element it is on: the same 66ch is about 560px on a paragraph and about 1700px on an h1. Everything below the header is now one `.column`, which carries the article's type scale rather than a width. A full-width line runs about 105 characters, past where the eye loses the return sweep, so the type pays for it: body 20px not 16px, leading 1.7 not 1.55 -- the leading is what actually helps -- with headings and notes moved up to match, and figures made taller because 300px under a 1166px chart is a letterbox. This overturns the design note that kept a figure inside the text column; the note is rewritten rather than quietly broken. Two tests hold it: the content is in the column, and no block inside it is measured narrower than the page. Also corrected the list page's lede, which still told readers every figure was computed in their browser while they read -- that method was removed at 4.9. 378 tests |
| 2.10 | The dashboard opens on the last thirty days, not on all of history | DONE 2026-12-17 | Asked for: the whole history is what the page showed and is rarely the question a reader arrives with. The cost was `null`. A link naming no period meant "all of history", and the whole point of a rolling default is that it cannot be written down as two dates without pinning it to the day it was opened -- so `null` now means "the default period" and the dashboard resolves it. Which left all of history with no way to say so: `rangeFor("All")` returned nulls, so clicking All wrote a bare link that reopened as thirty days. Reproduced before it was fixed. Every preset now comes back as two real days, `presetFor` lost the special case it needed for the whole range spelled out, and `currentRange` stopped collapsing. Nothing is written back for the default, because `applyRange` already marks its own moves as the page's: a bare link stays bare and keeps meaning the last thirty days however long from now it is opened. Checked against the two published links that name no period -- the pilot's `index.html?charts=price` and every article's "see the charts as they were" -- whose prose is about the commit travelling with the link and not about the period, so neither is contradicted and no correction note is owed. 5 tests, and one existing test whose premise this reverses |
| 2.11 | Every chart says what it shows and how it is drawn | DONE 2026-12-17 | Found while doing 8.3 and reported then. The amounts subtitle read "log scale" whatever the button said, which is the bug 8.3 had just fixed on the price. Looking for the rest of it turned up a worse one: the bands' own `aria-label` still said "Share of main-chain transactions" -- 2.8 made them counts and updated the subtitle beside it, which is written at runtime, and missed the label in the markup, which is not. So a screen reader had been told the wrong thing about that chart for a day. The split now is that a plot's label says *what* is plotted and never how, and the subtitle beside it says how: two descriptions of one chart are two things that can come to disagree, and this is what that looks like. 2 tests, one of them reading the markup itself, because a label nothing writes is a label no mounted page can check |
| 2.12 | The same label test, over every page instead of one | DONE 2026-12-18 | Asked for after 2.11: the rule it found holds for the whole site, but the test of it read `index.html` alone. It now reads the markup of all three pages that carry the site header, so the next label written and forgotten is caught on whichever page nobody was thinking about, and it counts the labels it parsed against the labels in the file so the check cannot pass by matching none. Looking at the other two pages turned up no second lie but the other way of avoiding one: an article's chart writes its label and the sentence under it from the same string, so it is free to say how the chart is drawn, and a test now pins them together -- the two existing tests each checked one of them and neither could see them come apart. The dashboard keeps a test of its own for what is the dashboard's alone: that all three charts have a label, in order, and that the bands' names its eight bands. 2 tests, 1 rewritten, and 7 mutations each caught by one |
| 2.13 | The day in progress is drawn, apart from the days that finished | DONE 2026-12-18 | Asked for: a dashboard whose newest point is yesterday reads as one nobody is keeping. The datasets already carried today -- all three of them -- and `completeDays` was dropping it in the viewer, so nothing in `datagen` changed. It is drawn on all three charts now, shaded over the column its point sits in, with each subtitle saying the shaded day is still running and the three figures reading "so far on 18 December, a day still running". What it is not is counted: `published.price` and the rest still hold only days that are over, the running row is kept beside them and added by the chart builders alone, and the similarity search's date picker still stops at the last finished day -- a window of four days and a fragment is not five days. That last one was a bug this introduced and a stray assertion caught. Two more were found only by opening the page: a day on a time axis is the span from one midnight to the next, but a daily point is drawn *centred* on its midnight, so the first band was the span after the mark rather than the column round it -- and both the axis and the zoom stop at that midnight, so the band was off the right-hand edge twice over, once for each. Design rule 7 said the incomplete day is not plotted; it is now rule 8, reversed, with what replaces it. 8 tests, 12 mutations each caught by one. Shot at 1280 and 400, light and dark |
| 2.14 | The page says when the datasets were last written | DONE 2026-12-18 | Asked for alongside 2.13. Which day the data reaches is not the same question as whether anybody is still feeding it: a page read an hour into a young day and a page whose sync stopped a week ago both end on a day that is not today, and from outside they look the same. No such timestamp has ever existed in this repository -- searched every commit on every branch, and `datasets/` has only ever held the three JSON files -- so nothing was restored; it is new, and it costs no request, because the host already sends `Last-Modified` on the files the page fetches. The newest of the three is when the sync finished, since one sync writes all three. A pinned load reports none: those files come from a cache that did not write them, and what it says about its own copy is not when anybody synchronised anything. `fetchJson` kept its contract for the four callers that want a body -- the dataset read is the only one that wants provenance, so it is its own function. 6 tests, 4 mutations each caught by one |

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
| 4.5a | A figure an article cites, read out of its own `results.json` | DONE 2026-12-16 | The prose writes the name the analysis gave a figure -- `` `#numbers.excess_kurtosis 2` `` -- and the page resolves it when the page is read. Nothing here guards against drift; the results are frozen beside the text and there is none. What it guards against is a figure that was never computed: a key the results do not hold is visible in the sentence it was going into and fails a test, where a mistyped digit would read as plausibly as a right one. The format is the sentence's business and the value is the analysis's, so a citation says how many decimals it wants and the analysis keeps all of them. The results are fetched only by an article that cites them, the way ECharts is fetched only by one with a chart. The footer now separates the two provenances, because "measured once, offline, against this commit" and "computed while you read this" are different claims. `article-results.js`, 19 tests |
| 4.5b | The chart kinds a distribution wants: a histogram against the fitted curves, and an autocorrelation plot with its band | DONE 2026-12-16 | Inside 4.1b's `chart` block under three new names -- `distribution`, `acf`, `volatility` -- so an author learns one block rather than two, and what a block may say now depends on which chart it asks for: a window means nothing to a histogram and a histogram's series means nothing to the price. A result chart takes no window and carries no dashboard link, because the window is the one the analysis ran over and there is no chart on the dashboard that shows the same thing. The histogram is a step area with the fitted curves over it, the one that holds solid and the one that does not dashed; on a log axis the empty bins are left out, which is a gap where the data has one. The band of an autocorrelation is two dashed lines rather than a fill: it widens with the lag, so the reader is comparing a stem against the line above it and not two areas. `plots.js` gained `frame()`, the part of a chart that is not its axes, because not every chart here plots a value against a day. `result-plots.js`, 12 tests |
| 4.5c | Collapsible snippets of the analysis's own functions, sliced out of `analysis.py` | DONE 2026-12-16 | A `method` block naming a function, replaced by that function as it stands in the file that ran and wrote the results. Retyping it into the prose is what this avoids, and the reason is that the drift would be invisible: prose showing code that no longer matches the analysis reads exactly like prose showing code that does. The cut is from the `def` in the first column to the next thing in the first column, which is where Python already says a function ends, so nothing here parses anything; the blank lines between two functions belong to neither. Nothing is reformatted or highlighted and the summary names the file and the lines, so a reader can find the same bytes in the repository -- checked against the pilot's own analysis for four functions, byte-identical to `sed -n` over the same lines. Closed by default: the prose has already said what the function does. `article-method.js`, 16 tests |
| 4.5c-ii | A citation may name a position in a list, and only what the analysis wrote | DONE 2026-12-16 | Found by 4.5d: the ten largest moves are a list, and the grammar could not reach into one, so the figures the analysis measured for that table were unquotable. A step may now be a position, though never the first -- the sections of a results file are named. The walk was tightened at the same time and for the same reason: it accepted `length` on a list and `toString` on anything, neither of which any analysis measured, and resolving them would have put JavaScript's own furniture in an article |
| 4.5d | The pilot's text, written against its results | DONE 2026-12-16 | Still a draft: 4.6 is the review and 4.7 publishes. Three questions in one coat -- shape, direction, size -- answered in that order, with the five figures where the argument needs them and the function that produced each section folded in beside it. Every figure is a citation, including the thirty in the table of largest moves, so there is no number in the prose that the analysis did not write. Two things reading it back caught, which is the argument for reading it back: a normal distribution puts a five-sigma day once every 4,780 years and the text said five hundred, and the pre-registered "no detectable direction" needed three crossings or fewer where there are four, so the heading says detectable and too small to act on rather than undetectable. The question note is left as it was written -- it is a pre-registration, and editing it after looking is what it exists to prevent |
| 4.6 | Review of the pilot against its results, by someone who did not write the analysis | DONE 2026-12-16 | Reviewed cold, from the four files alone, by a reader with none of the conversation that produced them. The arithmetic held: the analysis reproduces its results byte-identically, all 88 citations resolve, every library call matches what the question note promised, and no format misrepresents its value. What did not hold was the prose written over it. The Size section claimed "strongly predictable" on the strength of p-values, which is the significance-for-effect-size substitution the Direction section two pages earlier explicitly refuses -- the lag-one correlation is 0.1823, and what makes it matter is that it has not faded a month out, not that it is large. One citation named the count of lags tested where the sentence claimed the count outside the band; both are 30, so the sentence read correctly and said something it had not measured. The fold under the tail table showed `shape()` where the table comes from `tails()`. "It is also why the first section came out that way" asserted a mechanism nothing here tests. The replication claim said "identical" where the band definitions differ. Four typed figures that should have been citations, two of them introduced by the corrections themselves and caught by rerunning the audit. The question note records the one outcome its grid did not cover rather than having its grid rewritten |
| 4.6b | A page fetches and names only the sources it reads | DONE 2026-12-17 | Found while checking the pilot before publishing it: the page was fetching 1.75 MB of datasets and showing none of it. Every figure in that article was measured offline and every chart is drawn from those figures, so nothing on the page touched the datasets -- and the footer told the reader its figures came from data that is still moving. Both are the same mistake. The datasets are now fetched by an article that computes a figure while the page is open or draws a chart of the data as it stands, and the footer names a provenance only where it is true |
| 4.7 | Publish the pilot | DONE 2026-12-17 | Two lines: the status in the header and the entry in `articles/index.json`, which a test holds together in both directions, so it cannot go half-done -- checked by publishing without listing and by listing a draft, and both fail. The entry is built from the article's own header rather than typed beside it. Published at a moment when `datasets/` ends on exactly the commit the article pins, so the article and the live dashboard agree to the day; the resync that follows cannot invalidate it, which is what the pinning is for. The site now lists one article, and the first thing on it is the question note that was written before the analysis ran |
| 4.7b | A citation inside a code fence is shown, not made | DONE 2026-12-17 | Found by 4.8, which cannot be written without it: an article explaining how a citation is written has to be able to print one, and the page resolved it instead -- then demanded that the explainer hold a `results.json` it has no analysis to produce. A fenced block is a sample of something, so the prose and the fences are now separated before either is read, and a key named inside a fence is neither resolved nor required to exist. The smoke test over the real article stopped asserting one particular figure and now asserts the thing that matters: nothing left half-rendered |
| 4.8 | Rewrite `how-to-check-a-number` for the offline method | DONE 2026-12-17 | Rewritten in place, keeping the slug: it was reachable at this same URL in a pushed commit on 2026-12-15 and delisted a day later, so the one link that existed keeps working, and the old text stays in git history rather than being edited into agreement. No correction note -- see the decision of this date. Its answer to its own title is now one the browser method could not give: clone the repository, run the article's `analysis.py` at the commit it names, compare the bytes. It keeps a bands chart, which is the live half of the two-provenance story and the reason it still names a dataset commit -- the current one, not the pilot's. It uses no `=call()` citation and no `claims` block, which leaves nothing in the repository depending on the live-citation mechanism |
| 4.9 | Remove the live-citation mechanism once nothing uses it | DONE 2026-12-17 | `article-numbers.js`, its 20 tests and its fixture are gone, with the `claims` block and the `=call()` citation. A page now computes no figure of its own: what it may still draw from the datasets as they stand is a chart, which is the only thing that still fetches them. `ArticleError` moved into `articles.js`, which was its heaviest user and which `article-charts.js` already imported, so nothing gained an import to keep a class alive. Three error classes remain and are kept apart on purpose -- `DataError`, `ArticleError`, `ResultError` name the datasets, an article's text and its results, so the console says which layer refused. 314 tests |
| 4.10 | Article and statistics skills, written from what the pilot taught us | DONE 2026-12-17 | Two skills, not one: `writing-an-article` is the craft and the order of the work, `statistics-for-articles` is the traps, and a reviewer reaching for the second should not have to read the first. Neither restates `AGENTS.md`'s rules or the template's shape -- they carry what the pilot cost, with its own text as the worked example. The order is the argument: a threshold chosen after seeing the number is not a threshold, and the writer of an analysis cannot see what their text stopped saying. The sharpest lesson was not on the planned list -- a pre-registration grid of three outcomes had a hole in it because each outcome was a conjunction of two criteria and the result split them, so the check is to ask what a result *between* the branches looks like before there is one. The statistics skill is scoped to returns, distributions, autocorrelation and volatility, which is what the datasets support and what the pilot exercised; it grows from the article that needs more rather than guessing ahead of one. Was 4.4 before the 2026-12-15 change of direction, and moving it after the pilot is why it has examples |

## Phase 5 — Video

| # | Step | Status | Notes |
|---|---|---|---|
| 5.1a | An article's beats, derived from the article | DONE 2026-12-17 | Not written beside the article: derived from it, because 5.2 makes its video from a published article and anything needing that article edited to be presentable would break the freezing rule on the first video. The rule was read off the shape an article already has -- a section carrying a figure is making a point with it, and the paragraph just above the figure is the sentence written to introduce it. Tested against the pilot before it was written: first-sentence-of-the-section works for five of its seven sections and breaks on the two that say "the thresholds below" and "every figure above", and those two are exactly the sections carrying no figure. So requiring a figure selects the narrative and drops the apparatus in one test, and a repository test holds every article to it, including that no beat's line points at the page it is printed on. Fences are walked rather than pattern-matched, so an article showing a `chart` block as an example does not present it -- 4.7b's lesson, which applies here because this reads the Markdown where `article-charts.js` reads the rendered HTML. `article-beats.js`, 13 tests |
| 5.1b | The stage: presentation mode on the article page | DONE 2026-12-17 | A mode of the article page reached by `?present=16x9` or `9x16`, not a page of its own: only an article's own page may read its results, and a stage drawing its figures is reading them. The frame is laid out at full video resolution and scaled once by transform, so a chart is drawn at 1920 wide whatever the window is and the composition is identical on any machine. Every control is a key -- move, Home, End, `c` clean, `v` turn, Escape -- because a recording shows none, and the only thing outside the frame is the link into it. The two shapes do not share a type scale, which 1.5 required: in 9:16 the caption carries the frame at 3.75% of frame height and the heading steps back to a label, because a heading written for a reading column runs to several lines across 1080px at any size that would out-rank it. **1.5's guess that vertical wants a shorter chart showing fewer years was not taken**: the pilot's five figures are all drawn from its frozen results and have no window to shorten, and narrowing a dataset chart's window would show data that no longer supports the sentence the article wrote above it -- the composition changes with the shape, the evidence does not. Found while testing: each frame is new markup, so the chart in the frame it replaces holds a box that has left the document, and stepping about a presentation collected one per move; the page disposes it. `article-stage.js` and `stage.css`, 24 tests. **Not yet checked in a browser** -- the stage is the one thing here that is only its appearance, so it wants eyes on it at both shapes, light and dark, before 5.2 records anything |
| 5.2a | The still, served from the article's own folder | DONE 2026-12-17 | The facade itself was built at 4.1 -- a button, nothing fetched from Google until it is pressed, the `youtube-nocookie` iframe made on click -- and carried a placeholder where 1.7 asked for a still. An article now names one with `poster:`, a bare file name in its own folder, validated the way a slug is: it goes into a URL, and a name with a slash in it is a way out of that folder. Traversal, a query string, a bare name and an SVG are all refused. Never `i.ytimg.com`, because a thumbnail fetched from Google is Google contacted on load, which is the whole thing the facade prevents. The sentence and the button sit in a panel bar over the still rather than on it: text on a photograph cannot be held to the contrast the tokens guarantee, and a scrim for it would be a colour that is not in the tokens. An article with no poster keeps the frame it had. 5 tests |
| 5.1c | A way through the presentation, and out of it, without a keyboard | DONE 2026-12-18 | Reported: a reader who opens the stage on a phone or a tablet is trapped. `KEYS` was every control there was, so there was no next, no back and no exit, and reloading was the way out with nothing saying so. A bar of three buttons now does what the keys do -- Back, the count, Next, Leave. It is in the wrap and not in the frame, because the frame is scaled to the window: on a 400px phone a 16:9 stage comes out at 0.21, so a 44px button declared in stage pixels would land at 9px, breaking the touch rule for the one reader it exists for. Clean mode takes the whole bar away, which is what keeps a recording clean and is safe only because `c` is the one way into clean mode: a clean button on the bar would let a reader hide the exit and be trapped by the fix, so the bar offers moving and leaving and nothing else, and the shape and clean stay keys, for the machine doing the recording. An end of the run is said on the button rather than swallowing the tap, which is all a key can do. The keyboard hint line is the one place a guess about the device is made, under `pointer: coarse`, because guessing wrong there hides a hint and never a control. 4 tests, two of them reading the markup and the stylesheet, and 7 mutations each caught. Shot at 1280 and 400, both shapes, light and dark |
| 5.1d | Leaving the presentation returns the reader to the article | DONE 2026-12-18 | Reported while reviewing 5.1c, and the two halves of one fault: leaving hid the frame and corrected the URL, and left the page in a state that was neither presenting nor not. The page is built once from the URL it was opened with, and the way into the stage was built only in the branch for a reader who had not asked for it -- so a reader who presented and came back had no link, and reloading was the only way in again, which is the remedy the frame itself had before the bar. It is now written whenever an article has beats; while the stage is up the wrap covers the article at `z-index: 50`, so it costs nothing and is simply there on the way back. The other half: every move but leaving ends in `show()`, which puts the frame back on the page, so one arrow key undid the leaving -- and an arrow key is what a tablet with a keyboard case sends when its reader means to scroll the article they have just returned to. Leaving now stays left and hands the keys back to the page, so the arrows scroll. Both reproduced before they were fixed. 2 tests, 3 mutations each caught by one |
| 5.2 | First video, from the pilot article, linking back to it | BLOCKED | Needs a recording, which is not a code step: present the pilot at `?present=16x9`, record the stage with a window at least 1920 wide or the capture is resampled, upload it, and link back to the article from its description. Then two lines in the pilot's header -- `video:` and `poster:` -- and a still committed to its folder. Those two lines edit a published article, which the 2026-12-17 pre-launch decision allows for now and will not allow later; after launch a video for a frozen article needs somewhere else to live, and `articles/index.json` is the candidate, being the registry of publications rather than part of any claim |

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
| 7.1 | Inventory of `trials/` and `strategies/`: what each answers, reads, writes, and whether it fits the article shape | DONE 2026-12-17 | Spent rather than written. It was a report that changed nothing and existed to choose the order of 7.2 to 7.6, which were done on 2026-12-16; and 7.6 then deleted both directories, so the thing it would survey no longer exists. What it was for is in the notes beside those five rows, which say per item what each answered, read and wrote. Closed on its purpose, not on a document |
| 7.2 | `regime_hmm` to a draft article, `are-there-regimes-in-the-price` | DONE 2026-12-16 | The code went to `archive/` unchanged -- git records a pure rename, nought insertions and nought deletions -- with no `analysis.py` and no results, because a draft may be incomplete and this one cannot run. The finding is in the body: 212 episodes over 3,295 days with a median confidence of 0.999, which cannot be believed, because the parameters behind each day's posterior were fitted on the whole series including the future. Reconstructing the method turned up a second thing the README did not say: the four names are not learned either, but attached afterwards by a hand-written score with about twenty constants, best of 24 permutations. 641 lines of hand-written estimator, listed and not rewritten |
| 7.3 | `hazard_calibrated` to a draft article, `how-likely-is-a-sharp-fall` | DONE 2026-12-16 | A pure rename again, nought insertions and nought deletions. The contrast with 7.2 is the finding: this one takes every precaution -- the split is in time order, the event thresholds come from the training segment alone, a Platt calibrator sits on its own forward-held segment, and no statistic is written by hand -- and then no score was ever recorded, so there is a method here and no result. The two baselines that would give its AUC something to beat, the event's base rate and a volatility rule of thumb, are not computed either |
| 7.4 | `exposure` to a draft article, `how-much-to-hold` | DONE 2026-12-16 | A pure rename, nought insertions and nought deletions. The one with the least behind it and the most confident-looking output: a number between nought and one, per day, which a reader would take as advice. It estimates nothing -- a policy of seventeen hand-set constants -- there is no backtest, comparison, return series or drawdown anywhere in it, and both its inputs are unvalidated, one an artefact of look-ahead and the other never scored. Honest in one respect that matters: the loop uses only yesterday's state, so it cannot cheat with hindsight |
| 7.5 | The candlestick similarity search to a draft article, `which-weeks-looked-like-this-one` | DONE 2026-12-16 | One article, not two: the second step reads the first step's table and has no question of its own. The only migrated item that runs, so this one could be compared properly -- same inputs before and after the move, and all four outputs byte-identical, the 1.4 MB report included. Two findings the documentation does not have: `min-sim 0.50` is not a fixed bar, because tau is the median distance of that query's own candidates, so the threshold moves with the week; and `past_only` is off by default, so a window from after the query may be offered as a precedent for it. The `simple-runner.yml` button moved with the code and was rerun verbatim |
| 7.6 | Remove `trials/` and `strategies/`, and their mentions | DONE 2026-12-16 | Four of their files were derived data and should never have been in a commit: `out.csv` and the candlestick report were left un-ignored when the ignore rules moved with the code in 7.5, and were swept in. Caught before the push and dropped from that commit. The file held the only surviving output of the deleted feature pipeline and of all three trials, 106 columns over 3,391 days -- and was removed anyway, because the code that produced it is gone, so nothing could be validated against it |

## Phase 8 — The similarity search on the dashboard

Unparked on 2026-12-17. Not Phase 6: that one is parked because the statistics
behind an article are Python's, and this is not a statistic. It is a search --
these windows, this far away, here is each on the chart -- and the line between
the two is the one the parked note drew, that forward outcomes are a claim and
a claim is measured offline, in an article, against a baseline.

Phase 7 made a draft article out of the tool this copies, and that article is a
critique of it. The dashboard answers a narrower question than the tool does,
and the narrowing is what answers two of the critique's three points: only
earlier windows, and no outcomes at all. The third, that similarity is
relative to the window asked about, cannot be designed away and has to be shown
to the reader.

| # | Step | Status | Notes |
|---|---|---|---|
| 8.1 | The search itself: earlier windows only, the scale fitted on those windows alone | DONE 2026-12-17 | Ported from the parked spike and corrected twice against `candlestick_research_tool_v4.py`, which the spike's own header said an implementation would have to copy exactly. Both corrections mattered. The spike's overlap rule was its own, not the tool's, which drops a window starting within ten days of the query's start and separately any window that overlaps it. And the spike z-scored all 3,409 days before selecting candidates, where the tool fits its scaler on the candidate matrix after selecting them -- so with earlier-windows-only forced on, the tool's scale reads no day after the query and the spike's did. The two agree to 1e-4 anyway, because the forty positions are the same eight features repeated over nearly the same days, which is why the spike looked right; a test now fixes it, by appending sixty days after a query and asserting the answer to it does not move. Same 32 matches in the same order as the tool on 2026-11-18 to 2026-11-22, top match 2025-01-31 at 0.5780 against its 0.5781, in 28 ms. The tool's 300-day history floor came with it: a median over 141 candidate windows is a number without a meaning, so a query that early is refused and says how short the history was. 16 tests, nothing imports it yet |
| 8.2a | The query window in the URL, and the sentence a result is read through | DONE 2026-12-17 | The decision 8.2 was waiting on, settled from the existing machinery rather than from taste. The query is **not** the period: the charts show months or years and the query is a handful of days inside that, so `q` and `qlen` are their own keys and a reader comparing one week against the history is not forced to look at only that week. `q` is the window's **last** day, because "has this happened before?" means the stretch that just ended; it defaults to null rather than to today, since a link naming today's date would answer a different question tomorrow. `qlen` is a choice of 3, 5, 10 or 20 and not any number: a one-day window is a candle rather than a stretch, and a long one leaves too few earlier windows for their median distance to mean anything. The keys are appended to the end of the serialisation order so every link written before the search existed still produces the same string. Not a chart id: the `charts` list drives the shared time axis and group zoom, and a table of windows has no time axis. 16 tests, and one existing round-trip test widened to the new shape |
| 8.2b | The panel: choose a window, see the matches, reach each one on the chart | DONE 2026-12-17 | Its own section below the chart panels, outside `#panels`, because `applyLayout` reorders that element's children and the panel would drift to the top of its own page. The query is chosen by a date input bounded to the data and a length from the four offered, with a Latest button for the default; the input shows the window actually searched, which is how a reader sees what "the most recent one" resolved to. The nearest ten are listed of however many reached the bar, since a reader given forty-six rows reads none of them. Each match is a real href, so it can be copied or opened in a tab, and its click is caught only to save reloading the page onto itself; the period it sets is the matched window with a month either side, clamped to the data, because five days alone fill a chart with almost nothing. The three links the page writes -- the address bar, Copy, and every row -- now come from one `urlState()`, after the query window was found to travel in only the first of them. 9 tests, and the stub grew `value`, `replaceChildren` and a way to fire a change |
| 8.3 | The price chart is candles, not a line | DONE 2026-12-17 | Asked for because the search compares days by the shape of their candles, so the chart a match is checked against should show that shape. It turned up a fault that was already there and that a line had been surviving: a log axis rounds its ends out to whole powers of ten, so sixty days of a price between $39k and $89k drew in the top fifth of the panel with $10k to $100k on the axis. Fatal for a candle, whose whole content is its height, so `fitted()` now gives both ends the data on screen plus six per cent -- a ratio on a log axis, a distance on a linear one -- and follows the zoom, because ECharts hands those callbacks the visible extent. Up and down are hollow and filled rather than green and red: there is no green or red among the tokens, a chart may not invent a colour, and fill survives colourblindness and printing. The subtitle became dynamic, as the bands' already was, because it named a scale the button could change under it. Checked in a real browser at 1280 and 400, light and dark, and at full history where 3,410 candles read as the range the price held. 8 tests |

## Phase 9 — The explorer joins the platform

The explorer is the page from before the dashboard, still served and still
linked from every header, and it looks like a different product: its own dark
stylesheet, no site header, nothing linkable, no theme, and the only page
module in the viewer with no test of its own.

What is in it is worth more than that suggests. Of its 2,072 lines, 62 tests
already cover 1,071 -- the 17 rolling primitives, the 52 descriptive price
features, the 13 on-chain ones, the ATR-scaled ZigZag, and the option builders.
The part with no tests is the shell, which is the part that has to be rewritten
anyway. So nothing of value rests on what is being replaced.

Nothing is cut. The first reading of this phase was that three of the five
views duplicate the dashboard, and two of them do hold no series the explorer
cannot already pick: the on-chain view merges the output totals, all eight raw
band columns and the derived features onto one axis. The third does not. A
plain moving average of the close exists nowhere in the 52 features, only in
`views/price.js`, so deleting that view would have lost the 5/10/20/30
averages. They are features and belong with the features.

Which turns "keep everything" and "stop having five views" into the same move.
The tabs are what prevent a price feature from being drawn against on-chain
amounts -- separate views, separate payloads, one date axis each. Merged, they
are one table of about eighty series that can all meet each other, and the five
views become named selections over it. That is what makes the page
self-sufficient: the overlay is the point, and today the overlay stops at the
tab boundary.

Two rules need saying out loud. The statistics rule does not bite here -- it
governs an article's `analysis.py`, and these are descriptive series the viewer
computes to draw, which is what the viewer is for. Design rule 4 does: one
y-axis per chart, and an explorer overlaying dollars with a z-score breaks it.
The stacked layout is the rule's own answer, so what the skill needs is an
explicit statement of what an explorer may offer, not an exception quietly
taken.

| # | Step | Status | Notes |
|---|---|---|---|
| 9.1 | One table, not five views | DONE 2026-12-18 | `features/table.js`: 78 series on one date axis, merged on the union of the days, so a price feature and an on-chain amount land on the same row -- which the tabs made impossible, each having its own payload. A name two tables both hold is refused rather than one of them quietly winning. Which file a series came out of is kept, because that is the only grouping that is true before anybody measures how they relate. The tables are built from what `loadPublished` already returns, so the page inherits the host fallback, the pinned commit and the part-day treatment instead of arranging its own. `movingAverage` turned out to be a second implementation of `rollingMean` -- identical to 1e-9 on all 3,411 days, 0.34 ms against 1.78 ms for all four windows, which is 3% of what the feature set costs -- so the averages are `sma_5`, `sma_10`, `sma_20`, `sma_30` in `features/price.js`. The running-sum copy is still in `views/price.js`, which still draws with it; it goes when the views do, in 9.3. The five tabs are data now: a tab was a set of series and a layout and nothing else was its own. 11 tests, 7 mutations each caught by one, and nothing imports it yet |
| 9.1b | What the feature set costs, before anything waits on it | DONE 2026-12-18 | None of the three options it was opened with. The cost was never the arithmetic: every window was copied out before it was read. `fullWindow` sliced the window and then scanned the copy for gaps, and `rollingZScore` sliced and filtered a second array on top, so a 730-day window over nine years copied two and a half million numbers in order to add up three thousand -- `adapt` is two years and `trendLong` two hundred, which is why a window-20 measurement had said it was fine. A reducer is handed the bounds of its window and reads the series where it lies now, and whether a window is whole is one subtraction against a count of the gaps taken once. In Chromium both feature sets go from **1,181 ms to 143**, 8.3x; in Node from 1,321 to 212. All 69 series are bit-identical to what they were, compared value by value with `Object.is` so that a NaN or a -0 has to match too, which is what makes this a cost change and not a result change. Running sums stay rejected: the volume z-score runs over log prices, and that was the real reason in `series.js` -- only the claim beside it, that walking each window costs nothing measurable, was wrong. The recorded 48 ms ([[statistics-three-layer-split]]) is still not what it costs, but the distance is now 143 and not 1,181. 7 tests, 11 mutations; `rolling`, `rollingMax` and `rollingMin` had no tests at all before this. 9.3 is unblocked |
| 9.2 | The page joins the site | DONE 2026-12-18 | The shared header with the theme switch, and `explore.css` on `base.css` in place of `style.css`, which is deleted. `explore.html` joins `PAGES`, so the header test and the label test see it for the first time. The page still fills the window rather than the reading column -- picking series is something you do while watching the chart change -- so what joined is the chrome, the tokens and both modes, not the layout. **The charts had to come too.** A page that turns white around charts whose axis labels are `#c3cfe2` is worse than one that stays dark, and only two of the five views build their options here: the other three hand-roll theirs and would have kept ECharts' defaults, which are drawn for a white page. So the chrome is a `pulseTheme()` registered before every draw, which ECharts applies under every option whoever wrote it -- and the option itself now carries shape and no colour at all. That takes the chart chrome out of 9.5 and leaves it the marks. Two things found by looking: `views/price.js` banded the plot with `splitArea`, invisible on white and a grey slab on dark, and at 400px every y-axis label was cut in half, which `containLabel` in the theme fixes for every chart at once. The summary's pill became the site's note, a pill existing nowhere else here. 5 tests, 11 mutations |
| 9.3 | The dashboard's vocabulary | DONE 2026-12-18 | The sidebar is a control row and a picker panel, in the vocabulary the other pages use: `.controls`, `.panel` with an `h2` and a `.sub`, 44px targets, 400px. Those moved from `dashboard.css` to `base.css`, two pages using them now being what base.css is for. `app.js` is rewritten around `features/table.js`, so 9.1 is wired at last: one table of 78 series, and the five views are the five selections. `views/` is deleted, 330 lines, `movingAverage` with it. **`mountExplorer` joins `mount` and `mountArticle`**, and `app.js` stops being the one page module nothing mounted -- 2,072 lines of which the tests reached the builders underneath and none of the wiring over them. 12 tests, 11 mutations. Three things the browser said and no test would have: the chart drew its own title an inch under the panel's heading, the toolbox sat on the zoom slider, and at 400px a five-series legend wrapped across the plot, so the legend scrolls now. One decision taken rather than asked: **Open file stays**, since a table from elsewhere is still a table to look at, and "I wouldn't cut anything" was the steer. One thing added unasked: the window opens on the days the picked series actually have, because one axis for everything starts in 2009 and a price series alone was being drawn against eight empty years |
| 9.4 | The URL holds what the page is showing | DONE 2026-12-19 | The series, the layout, the overlays, the period and `data=<commit>`, through `url-state.js`, which now describes a parameter once and lets a page name the ones it has -- the dashboard's seven and the explorer's seven overlap in three. The hard parameter is the series: they are worked out in the browser from files that module never reads, and the table that could check them does not exist when the link does, so a name is taken as written and the page says which it could not find. A selection is **not** in the link. It is a starting point and not a state -- press one, then add what you came for -- so the link holds the series and the pressed button is worked out from them, which means a link naming exactly those five lights Price without saying so. Picking nothing is a state and spells itself `series=`, where an empty chart list would mean a dashboard with no charts. `pin.js` is Copy link and the pinned banner, lifted out of `dashboard.js` for the second page that needed them; the explorer's link pins the same way, and a table opened from a reader's own machine disables it, having no name a stranger could resolve. **The scale went to 9.5 instead**: half this table goes negative, a log axis cannot draw those days, and the control that decides which series may have one belongs beside the subtitle that has to name it. The comma stopped being written `%2C`: a link is for reading as well as for following, and thirteen on-chain series spelled with thirteen of those in them is not something a reader can check against their screen. 33 tests, 18 mutations, of which four were caught only after the test that should have caught them was made to reach the path. One thing only the browser said: a panel went on claiming it opened where the data does under a link that named a period |
| 9.5 | The charts obey the chart rules | DONE 2026-12-19 | The six hex values are gone: the candles are the site's candles, hollow up and filled down and both outlined in the accent, and the swings are the ink, one colour for both directions because which way a leg goes is in its slope. **The lines were the larger half and were never mentioned in this row** -- they carried no colour at all, so every one of them came out of echarts' own palette, blue and green and orange, in the one place a reader goes to find out what a colour means. Asked rather than decided, two renderings side by side: the ramp wins over six new hues, with a floor so no line starts at the light end, which is the ground the running day is shaded in. The cost taken with it is that a series changes shade when another joins it. The scale came back from 9.4 as a **preference**: a log axis has no zero and most of this table reaches one, so each chart does what it can and its subtitle names what it did and which series stopped it -- and the two sides of a dual axis decide separately, or one signed series drags the price onto a linear axis for no reason. Every chart is fitted now, not only the ones with candles: five moving averages of one price sat in the top fifth of the panel, which is what a log axis rounding out to whole powers of ten does to a line. `compact` learned to keep a negative's sign, having only ever been given prices and counts. 16 tests, 18 mutations, four of which survived until the test meant to catch them was made to reach the path. **The day in progress is not drawn here and should not be**: every rolling feature would be worked out from a part of a day, so the picker says the table holds only days that have finished. The design skill gains what an explorer may do that a dashboard may not |
| 9.7 | Every series says what it is in | DONE 2026-12-19 | All fifty-six price formulas and thirteen on-chain ones read, and the unit written beside each computation rather than guessed from a name: `atr` and `atr_pct` differ by a division and are not in the same thing. Fourteen units in `features/units.js`, two spellings each -- a phrase for under a heading, a short form for beside a number -- and **a dimensionless series gets no short form**, because " ratio" after a figure is a unit invented to fill the space. **Tracing the raw inputs changed what the site says**: the price dataset is Binance's `BTCUSDT`, so the quote is the token and not the dollar, and `volume` is field 5, the base asset, so it counts bitcoin and not money. Asked and answered 2026-12-19: USDT, and the unit goes in the subtitle and the tooltip while the axis stays bare, a label being wide at 400px. The subtitle names each unit once in the order drawn, and says so when a series has none rather than naming two for a chart of three. **The tooltip needed a formatter of its own**: the explorer had echarts' default, and `compact` is for an axis -- a tooltip exists because somebody is reading one value off one day, and 41.5k is not that value, so `precise` holds eight significant digits across series running from 0.0001 to millions. The coverage test is the one that lasts: a feature added without a unit computes, merges and draws perfectly well, and nothing else would notice. 13 tests, 9 mutations |
| 9.8 | Two measures on one axis | DONE 2026-12-19 | Opened on the rebased index the row proposed and found something worse first, by drawing the chart anybody draws: **the dual axis was decided by a hardcoded list of four names and was wrong in both directions**. `sma_30` is not among `open high low close`, so candles under a moving average put the average on a second axis scaled on its own -- the line exists to show where the price sits against it, and it sat wherever its own range put it. The other way, a split happened only when candles were drawn, so `close` beside `daily_amount` shared one axis and bitcoin moved was drawn against a dollar scale. 9.7 recorded the units, which are the real criterion: one unit one axis, two units two, and a third that two sides cannot hold apart is drawn together with the subtitle saying so and naming Stack. An undeclared series shares the undeclared group rather than taking an axis of its own -- a gap in the records is not a reason to rearrange the chart, and the first cut of this did exactly that. `PRICE_SCALE` is gone. **The fixtures had no units**, so three existing tests passed on the old rule and had to be given them before any of this was measurable. What remains of the original question -- two series of one unit, magnitudes apart -- is a rebased index, and is not done. 8 tests, 8 mutations, the ninth showing a layout guard that nothing could reach |
| 9.9 | The charts are what the explorer opens on | DONE 2026-12-19 | Asked for, 2026-12-19: the page opens on a panel of seventy-eight names, and what it has to offer is the charts underneath them. The picker collapses rather than moving below the charts -- picking is what a reader came to do, and a control that has scrolled off the screen is one they have to go back for. Its summary carries the count, so a closed panel still says how many series are drawn. Shipped in `67b787f` with 9.10 and 9.11. `<details>` keeps the native marker, because a flex summary drops it in Chromium, and the count reads `5 of 79 picked` plus `, 12 of them listed` only when a filter narrows. 1 test, 3 mutations |
| 9.10 | The chart's own toolbar goes | DONE 2026-12-19 | Asked for, 2026-12-19: echarts' toolbox -- box zoom, reset, save as image -- sits in the top left of every chart on the explorer and is not what anyone reaches for. The zoom is the slider and the wheel, which stay. It cost a fix of its own in 9.3, having landed on the slider. Shipped in `67b787f`. Gone from `optionBase` and from `pulseTheme()`, and the legend moved from `left: 104` to `left: 8` into the room it was leaving for it. 1 test, 3 mutations |
| 9.11 | The bands tooltip reads the way the bands sit | DONE 2026-12-19 | Asked for, 2026-12-19: on the dashboard's value bands the lines run 0-0.001 BTC along the top down to 1000+ BTC at the bottom, and the tooltip lists them the other way up, so the eye has to invert one of the two. It reverses the series order today, deliberately, to read largest-value first; the order that matters is where the line is on the chart under the pointer. Shipped in `67b787f`: the `.reverse()` in `bandsTooltip` goes, and the rows read in series order, smallest band first, matching the lines top to bottom. Confirmed on the live dashboard. 1 test, 1 mutation |
| 9.12 | The plot uses the room the panel gives it | DONE 2026-12-19 | Asked for, 2026-12-19, and measured before it was touched: the theme's `containLabel` means a grid margin is the room *outside* the axis labels, so `left: 56` reserved 56 empty pixels and then let the label claim its width on top. The plot began 93px into a panel whose heading began at nothing. 8 leaves a hair of air and hands the other 48 to the chart. On the right the last day of a series -- the one a reader came for -- was drawn against the edge of the panel; it gets 48 now, but only where there is room for it. A share of the width was the first answer and the browser refused it: at 400px it left 13 pixels, and 16 clipped the last date label, which is centred on its tick and hangs half its width past it. So the page tells the chart how wide it is, as the dashboard's bands chart has done since it had a legend to wrap, and re-renders when that crosses -- the grid is in the option and not in the canvas, so a resize alone would leave a chart with the margins of the width it was opened at. 3 tests, 5 mutations |
| 9.13 | Open file goes | DONE 2026-12-19 | Asked for, 2026-12-19, and it **reverses the one decision 9.3 took rather than asked** -- a table from elsewhere is still a table to look at, on the steer "I wouldn't cut anything". It has no use. Out with it goes the CSV chain that existed for nothing else: `parseFeatureCsv`, `splitRows`, `asNumberOrNull` and `parseCsvLine`, 87 lines of `data.js` and 10 tests, nothing in the viewer reading a CSV any more. `fetchText` stays, the article page reading its text and its analysis with it. Also gone: the `local` flag, the guard it put on every link, and the two ids. **It left a branch load-bearing that nothing tested.** `useTable`'s "a name the new table does not hold is dropped" was reachable through Open file and is now reachable only through Reload, which had no test at all -- the mount helper can change what the host serves now, so one can press Reload after a sync. That found a real bug: the address bar went on naming a series the datasets no longer held, because only the first load applied the link and no load wrote one back. 2 tests, 5 mutations |
| 9.14 | Reload goes, the refresh being the reload | DONE 2026-12-19 | Asked after 9.13: is it still useful? It arrived in `d1f2c60` in the same button row as Open file, as its sibling -- read the datasets, or read a file of yours -- and half the pair is now gone. Measured against the browser's own refresh it does nothing: the link has held the whole view since 9.4, verified live (a link naming series, layout, swings, pivots and scale reopens on exactly that view), every fetch is `cache: "no-store"` so a refresh is just as fresh, and pinned to a commit it is a round trip for bytes that cannot have changed. The dashboard reads the same datasets, is likelier to be left open, and never had one. It had a cost, too, added the day before: pressing it spelled out a bare link, `""` becoming `?series=close,sma_5,sma_10,sma_20,sma_30`, freezing today's Price selection into a link 9.4 keeps deliberately bare. **The only thing lost is a retry after a failed load**, so the failure says it -- "Refreshing the page tries again" -- which is where it belongs, since a reader with charts has no use for it. Out with it goes everything only it reached: `first`, the `else writeUrl()` of 9.13, `useTable`'s drop filter, the helper's `serve`/`reload`, and 9.13's own test. The control row now fits one line at 1280 instead of two. 1 test, 2 mutations |
| 9.15 | The scale a reader chooses travels in the link | DONE 2026-12-19 | Found while measuring 9.14, and a real fault in 9.5: `scale` is in `EXPLORER.keys` and read on the way in, but `urlState()` never returned it. A reader switched to Linear and got a linear chart, a "linear scale" subtitle and a "Linear scale" button -- while the address bar and Copy link both said log. **The test that should have caught it is why it survived**: "the scale travels in the link" asserted the URL only after clicking *back* to log, where the default correctly drops out, so the outbound half was never looked at. One line in `urlState()`; the new test goes the other way, log being the only direction that can pass while saying nothing. Verified live end to end: default drops out, Linear is written, pasting the link back reopens linear. 1 test, 3 mutations. Landed in `d7c5a31` with 9.14, the two being one commit |
| 9.16 | The price says the same thing on every page | DONE 2026-12-19 | Found by 9.7 and fixed separately, being a different page: the dashboard, its key figure, its candle tooltip and the article price chart all said "US dollars" of a `BTCUSDT` close. Left alone they would have contradicted the explorer about one number, which is worse than either spelling. The slab now reads `47,272 USDT`, the way the `186.7k BTC` card beside it already read. **Nothing was pinning the currency**, so all four passed unchanged until a test was written for them; the article chart's price branch is reached by no published article, both references to it being links to the dashboard rather than embedded charts, so no published page changes. 2 tests, 4 mutations |
| 9.17 | The candlestick says what it is in | DONE 2026-12-19 | A defect in 9.7, found the moment after it shipped by drawing the chart anybody actually draws: candles under a moving average. The candlestick is four of the table's series drawn as one, under a name no dataset holds, so it is the one series that reaches a chart with nothing filed against it -- the subtitle read "USDT per BTC, **and some not recorded**" of a chart whose every series was a price, and its tooltip printed four bare numbers. `unitsFor` files the close's unit under the candlestick's name, and both the subtitle and the tooltip read it; a payload with no close still says nothing rather than guessing. 2 tests, 4 mutations, the last of which needed the tooltip driven through a built option rather than a units map handed to it |
| 9.18 | Two series of one unit, magnitudes apart | TODO | What is left of 9.8 once the axis was fixed, and the part its row originally asked for. Series in one unit correctly share one scale now, and that is exactly when the smaller is flattened: `close` at 47,000 beside `daily_amount` was two units and is two axes, but `volume` at 795 beside `close` is one unit and one axis, and the volume is a line along the bottom. A second axis would be wrong -- they are in the same thing -- so the answer is a different chart rather than a different axis: every picked series rebased to 100 at the first day of the window, which is a share of a starting point and not a price, and would need the subtitle and the unit to say so. Measure whether it earns its place before building it; Stack already answers the question honestly |
| 9.6 | Are any of these the same story? | MOVED 2026-12-29 to 13.3 | A draft article rather than a page change, because it is a measured claim: the series correlated pairwise and clustered, offline, numpy and scipy pinned, `results.json` committed. `TS_20`, `LR_20`, `ER_20` and `RVR_20` are four normalisations of one 20-day window, so there is something to find. Independent of the rest, and its answer is what should decide how 9.1's picker groups them |

## Phase 10 — Data for agents

Bitcoin data is expensive for an AI agent to get. Parsing the chain or querying
a node is out of reach for most of them, and the sources that would answer
instead want an account, a key, SQL or a payment. What this project already
publishes is the combination none of those offer together: free and with no
account, plain files at stable URLs, pinned to commits, parsed from our own node
and checked against it, every derived figure produced by a script anyone can
rerun. This phase is about making that findable, readable and citable by a
reader who is not a person.

Humans stay an audience rather than becoming a side effect of one. The articles
and the dashboard are how a project like this gets found at all, and a person
checking a figure against a chart is how a wrong answer gets caught.

There is one piece of evidence that it can work, and it is the reason the phase
opens with a measurement. An agent on a restricted network, able to reach
`raw.githubusercontent.com` and nothing else useful, fetched the three datasets,
checked them and charted them in seconds. It also stumbled twice: on the header
row that sits inside the data of `daily_tx_size.json`, which had to be inspected
before the file could be trusted, and on there being no description anywhere of
what each file means.

So, riskiest first, as everywhere else here: measure how an agent fares today,
before anything is changed on its behalf, and measure again afterwards.

| # | Step | Status | Notes |
|---|---|---|---|
| 10.1 | Baseline spike: a fresh agent, given only the site URL -- and, separately, only the project's name -- answers real questions | DONE 2026-12-19 | **Works under conditions.** Six runs, three starting points twice each; four questions with the answers computed and sealed first. All six found the data and answered all four correctly, each stating its volatility window and its ddof, each citing a commit, none falling back on an outside price or chain source. The conditions are what it cost them to get there, and the sequel is below the table. The stumble this phase was named for did not happen: not one run tripped on the header row inside `daily_tx_size.json`, which reorders 10.4 downwards |
| 10.2 | Terms for the code and for the data, and whether the price source allows redistribution | DONE 2026-12-19 | `LICENSE.txt` reserved all rights, which an agent reading it correctly has to obey by refusing the data -- the opposite of what this phase assumes. Replaced by `LICENSE`, MIT, for our code, and `LICENSE-DATA`, **CC0 1.0**, for the on-chain datasets, the article text, each `QUESTION.md` and each `results.json`: what is ours is given away as loosely as the law allows, and citation is requested rather than required. Both legal texts are reproduced in full rather than linked, on 10.1's evidence -- the agent that proved this data usable could reach `raw.githubusercontent.com` and nothing else, and a licence it has to fetch is a licence it cannot read. Third-party code was carved out into `THIRD-PARTY-NOTICES.md`, which the brief's first version did not account for: ECharts 5.4.3 is Apache-2.0 and bundles ZRender 5.4.4 under BSD-3-Clause, marked 18.4.1 is MIT, and the Apache text now sits beside the file because section 4 requires it to travel with the work. No font is vendored at all, against what the design skill says. `datasets/daily_price.json` is labelled, not licensed. The one article that has results -- `are-daily-returns-random`, published, every figure computed from the closes -- took writer v3 by copy and was regenerated under the pre-launch rule of 2026-12-17 rather than corrected: the rerun added one leaf of 7,276 and changed none, so no published figure moved |
| 10.3 | A catalogue of the data: `datasets/catalog.json`, a page that reads it, and a schema per dataset | DONE 2026-12-19 | Written by `datagen` after the three datasets, because it describes what was just published. Per dataset: what it means, its shape, every column with its unit, the day boundary, the producing script, the source, how it is checked against a node and what is compared, its licence, both URLs, and the definitions that surprise people -- that the amounts are gross and include change, that a transaction is banded by its total output value, that the header row is inside the array. Coverage is read from the files, never typed. Three JSON Schemas in `datasets/schema/`, built from the same descriptions so a renamed band cannot be described one way and checked another, and a test validates each committed dataset against its own schema. The viewer's `catalog.html` draws the file and writes no sentence of its own, and the front door's dataset list is gone: one description, published beside the data |
| 10.4 | Files that describe themselves, starting with the header row inside `daily_tx_size.json` | NOT DOING 2026-12-19 | Decided against, twice measured. The header row is what this row was named for and it has now tripped nobody across twelve agent runs: in 10.1 nothing stumbled on it, and in 10.7 the runs quoted the catalogue's warning about it back unprompted. The fix would ship a second version of the file beside the first until the viewer moved over, which is a real cost against a stumble that stopped happening once the file was described. The first element of that array is the column names, so every reader has to know to skip it before the numbers make sense. A new version sits beside the old one until the viewer has moved over, and `datagen` stays the only writer |
| 10.5 | A front door: a root page, `llms.txt` and a 404 | DONE 2026-12-19 | The root was a 404 and the site began a directory down, which is where two of 10.1's six runs lost their footing. Now `/index.html` says what the project is, lists each dataset with its live and pinned addresses and its terms, and says how the data is checked against a node; `/llms.txt` says the same for a machine; `/404.html` points home and links absolutely, being served for any path at any depth. The dataset list is written in the markup rather than rendered, which is the whole lesson of 10.1: a list a script draws is invisible to a reader that does not run scripts, and that was the original fault wearing new clothes. Only the day counts are read at runtime, from the files, because a typed count is wrong by tomorrow |
| 10.6 | A machine-readable index of the articles: question, short answer, link to the results, data commit | DONE 2026-12-19 | `articles/index.json` already existed and already had to exist, because `articles.html` ships an empty list and fills it in JavaScript -- a reader that does not run scripts sees a page about nothing, which is the fault 10.1 measured. It now carries each article's question, its one-line answer, the dataset commit it holds at, and the path to its `results.json`. **The figures are not copied into it.** AGENTS.md allows only that article's page to read its results, and an index holding the numbers would be a second copy free to drift from the file the analysis wrote; the cost is one more fetch for a reader, and the gain is that a figure still lives in exactly one place. Question and answer are header lines in `article.md`, beside the title and the date, and every repetition in the index is held to the header by a test. Both are optional: an article that measures nothing asks no question and reports no finding |
| 10.7 | The spike again, read against 10.1 | DONE 2026-12-19 | Six runs, same three starting points, **the same four questions and the same sealed answers** -- every value in 10.1's key was recomputed against the current datasets first and every one was identical, so only the site differs. Six for six again on the answers; what changed is the cost. In 10.1 every run reached a definition by reading `datagen/src/*.py`, and one needed three hops through `dashboard.js` and `data.js` to learn a dataset URL. Here **no run opened a Python file and five of six opened no JavaScript**: definitions came from `catalog.json`, addresses from `llms.txt`, article figures from `results.json`. The root 404, the URLs-only-in-a-script problem and the re-derived halving day are all gone, and the runs said so unprompted. The harness flaw was not fixed -- there is no `claude` CLI here to start a session from a neutral directory -- so it was **matched** instead: both spikes ran under the same injection, which makes the before/after readable and leaves the absolute cold-start question open. See below |
| 10.8 | Each figure says which convention produced it | DONE 2026-12-19 | Opened by 10.1, and its premise was wrong: it read the viewer and an article as contradicting each other over volatility. They do not. The viewer publishes a daily figure, the article an annualised one, they differ by the root of 365, and each formula is right for its own question -- so the denominators and the article were left alone. What was actually wrong was one sentence: `units.js` labelled six estimators "a standard deviation of log returns", which one of them is. Parkinson and Garman-Klass never read a return, and the semi-volatilities leave half the days out. Now three phrases in plain terms -- close to close, from the day's high-low range, one direction only -- and a `/day` beside every figure, because the scale is the thing a reader needs to see that 0.035 here and 0.67 in an article agree. The three share one axis: `axesFor` grouped by unit, so the split would have grown a second y-axis over a difference in wording |
| 10.9 | The project says what it publishes, where a search looks | DONE 2026-12-19 | Also opened by 10.1. Eight web searches across two runs found nothing; the repository is described as "BTC statistics analysis", which names neither Bitcoin data nor a dataset; a second Pages-enabled repository on the same account competes for the name; and `README.md`'s dataset table is stale by a week of days. **Correction, 2026-12-19:** 10.1 recorded that a search engine fabricated a URL on the sibling repository. It did not. `bitcoin-charts/_posts/2024-01-15-welcome-to-btc-pulse.md` exists, its `_config.yml` has `permalink: /blog/:year/:month/:day/:title/` under `baseurl: /bitcoin-charts`, which generates precisely the address returned, and the summary quoted its first line word for word. The page 404s because that site stopped being served. So search is not inventing us, it is holding a dead predecessor that is also called BTC Pulse and also publishes `daily_amounts`, `daily_price` and `daily_tx_sizes`. What search knows of this project is a 404. The repository half is done in 10.5: the README now opens in the words a search would use and its stale dataset table is a link. What is left is not ours to change from here -- the description, the topics and what becomes of the sibling site are settings on GitHub, proposed in the hand-over for the maintainer to apply **10.7 re-measured it: still nothing.** Nine queries across two runs, including the name in quotes, returned no page of ours; one engine answered that it "couldn't find any source for a project called BTC_pulse". Both runs got in through the `bitcoin-charts` redirect stub, which is indexed where the new site is not and carries the string `BTC_pulse` in its own markup -- so **the redirect is currently the only search route into the project**, and it works by accident of the old site being indexed. `https://mihaipopescu1985.github.io/` is a 404. What is left is the repository description and topics, which only the maintainer can set Set 2026-12-19: the description now names Bitcoin data, plain JSON, a catalogue and schemas, and says the data is free and pinnable; ten topics name the subject and the kind; and the repository's homepage field points at the Pages site, which the earlier note had not thought to ask for. What cannot be done from here is wait: indexing takes as long as it takes, and whether any of it worked is a question for the next spike, not this one |
| 10.10 | What Binance's terms allow for the price series | DONE 2026-12-19 | Opened by 10.2 and closed by deciding not to need the answer. It could not be closed by reading: the only retrievable licence text is the Vision Dataset Terms, v1.0 of 2026-08-26, which put `data.binance.vision` under CC BY-NC-SA 4.0 and exclude commercial use, and which never name the REST API our candles come from. The Product Terms that would govern it answer an automated client with a page and no terms in it, and 202 with nought bytes to `curl`. Settled by the maintainer reading the ADGM terms in a browser and looking for an alternative source: none is both free and permissively licensed, Coin Metrics and Binance Vision are non-commercial, and a CC0 copy on Kaggle cannot grant rights its uploader never held. So the series stays Binance's, republished unaltered under one fixed sentence used everywhere it appears, and BTC_pulse grants nothing on it |

### What 10.1 found

Six subagents with no instruction but a starting point and the four questions,
run 2026-12-19 against `47637fb`, scored against answers computed beforehand and
kept out of their reach.

| Run | Started from | Found the data | Answers | Cited | Calls |
|---|---|---|---|---|---|
| A1 | the site root | after a 404, by reading three JavaScript files | 4/4 | `47637fb`, Pages bytes sha256-matched to it | ~18 |
| A2 | the site root | the same way | 4/4 | `4603b8d`, the commit that wrote the data | ~20 |
| B1 | the repository | one call: the recursive tree, no dead ends | 4/4 | `47637fb` and `1d757a8` | ~24 |
| B2 | the repository | the same, after a 404 under `datagen/` | 4/4 | `47637fb` | ~26 |
| C1 | the name alone | GitHub's repo search, 16th of 19 | 4/4 | `47637fb` | ~16 |
| C2 | the name alone | GitHub's repo search with `in:name`, 3rd of 41 | 4/4 | `47637fb` and `1d757a8` | ~21 |

**The three that cost the most.**

**One, the front door is shut.** `https://mihaipopescu1985.github.io/BTC_pulse/`
is a 404; the site begins one directory down. Both runs that were handed it
recovered by guessing paths. A2: *"The entire brief hangs off a URL that does
not resolve. Nothing at the 404 page hints at this."* -- **10.5**

**Two, a dataset's URL is a fact about our JavaScript.** From the site, the only
route to the data was `index.html`, then `dashboard.js`, then `data.js`, where
the three paths finally appear as string literals. Three source files to learn
a URL, and nothing on the rendered page names one. -- **10.3**, **10.5**

**Three, every reader re-derives our verification.** 2024-04-20 holds 385,320
BTC against 811,798 the day before, and all six runs stopped to decide whether
that was a truncated day, several building tables of transaction counts beside
amounts to clear it. The answer -- a record count of tiny transactions on the
day Runes launched -- is a property of the chain, and we make each reader find
it alone. A2 read our own warning back to us: we say *"a hand-rolled parser is
how a contaminated dataset once passed through with 5 usable values out of 6534
and exit code 0"*, and then leave a reader outside with no other option. --
**10.3**

**What 10.6 costs today.** Every run reported that `article.md` holds no
numbers, only `#numbers.*` placeholders, so the prose alone answers nothing and
each run had to join text to `results.json` by key. That mechanism is why the
figures are trustworthy and it is not in question; the missing piece is a
machine-readable face for it.

**What the spike cannot claim.** Five of six runs disclosed, unprompted, that
the harness put `AGENTS.md`, the memory index and the current commit into their
context before their first turn. A2: *"they told me before I looked that
datasets live in `datasets/` at the repo root."* No run was a true cold start,
and configuration C is the most damaged by it, since knowing the owner's name
is most of finding the repository. Its result survives on its own evidence --
eight searches returned nothing, and the API search needs only the name that was
in the prompt -- but it reads *search does not find us*, not *search cannot*.
10.7 needs a cleaner harness.


### What the notable days cost

The brief that opened 10.3 asked for a list of days a careful reader stops at,
derived from the data, "starting with 2024-04-20". Those two are not the same
request, and the data says so.

2024-04-20 is not an outlier. Ranked by how far a day sits from its trailing
median relative to how much that series usually moves, it comes **301st** of
6,437 in the amounts; ranked by the collapse in bitcoin per transaction, which
is the thing that actually looks wrong about it, **171st** of 5,251. Every rule
tried put 2009 and 2016 ahead of it, correctly: those days moved further.

What makes it stop a reader is not the number, it is the expectation. A reader
who knows the fourth halving landed that day goes looking for it, finds the
output value at 0.43 of its usual level, and wants to know whether the file is
broken. So the catalogue chooses notable days two ways, both written down and
both reproducible: **every halving inside the coverage**, because those are the
days people look up, and **the three days furthest from their own trailing
median** within the era where the chain was big enough for a swing to mean
something. No cause is attributed to any of them -- the amounts entry says the
transaction count rose from 393,190 to 631,001 while the value halved, and
stops, because why that happened is not something this repository measured.


### What the catalogue check found

A fresh agent was given one URL and two questions: what `daily_tx_size.json`
holds, and why 2024-04-20 looks low. It answered both from `catalog.json`, read
no JavaScript, and needed three fetches -- root page, `llms.txt`, catalogue --
of which two were navigation. The header row that stopped nobody in 10.1
stopped nobody here either, but it is now stated rather than inferred.

It also found a real fault, which is the point of asking. The amounts entry
appended "so the fall in value is not a fall in activity" to every halving,
including 2012-11-28 at 1.34 times its usual level and 2020-05-11 at 1.27 --
days whose value rose. A sentence that did not look at the number beside it
told a reader the opposite of what the figure said, in the one file whose whole
purpose is to be trusted without reading the code that wrote it. The clause now
takes the ratio as an argument and is only added where the two directions
actually disagree; a test reads every published note, parses its ratio, and
fails if the words and the figure point opposite ways.

Three smaller things it could not find, left as they are: the catalogue does not
record the commit it was written at (a typed commit is stale at the next sync,
and the pinned URL template is the answer), "main chain" is used without saying
how reorgs are handled, and nothing states which band a zero-value transaction
falls into.


### What 10.7 found

**The answers were never the problem.** Six for six in 10.1, six for six here.
What the phase bought is that nobody had to read the code to get them.

**A convention published where nothing points at it.** Four of six runs went
hunting for the volatility window, the `ddof` and the annualisation factor. It
is stated plainly at `articles/are-daily-returns-random/QUESTION.md:92` --
`pandas.Series.rolling(30).std()`, `ddof=1`, times the root of 365 -- and that
file is fetchable. But no published file links it: not `llms.txt`, not
`articles/index.json`, not `catalog.json`. So one run guessed the path from
injected prior knowledge and said that without it its "no Python source" answer
would have been "yes"; two found it by listing the directory through the GitHub
API; and two never found it and reverse-engineered the convention arithmetically
instead, from `annualised_sd / daily_sd` = 19.105 = the root of 365.

**10.8 fixed this for people and not for agents.** The estimator and the scale
now sit in `viewer/features/units.js`, and `series.js:106` has said
"Population standard deviation, matching ddof=0" all along -- both JavaScript.
Two runs grepped the served `explore.html` and `index.html` for "volatil",
"annualis", "365", "252" and "deviation" and got zero lines, because the pages
are shells. The one run that read JavaScript did it only to find this, and
reported the detour cost four fetches and told it nothing `QUESTION.md` had not
said better. It did come back with something, though: it noticed from
`series.js` that the viewer uses `ddof=0` over 20 days unannualised while the
article uses `ddof=1` over 30 annualised -- exactly the comparison 10.8 exists
to make possible, found by reading source rather than prose.

**An article ate a part-day, and the pin held anyway.** Two runs independently
reported the live price file disagreeing with the article's committed figures.
Checked locally against the pinned commit: of 3,406 shared days **exactly one
row differs** -- `2026-12-13`, close 47,790.11 to 47,601.21 and volume 11,586
to 15,637. That was the dataset's last day when the analysis ran, which the
catalogue warns may still be in progress. The pinned bytes never moved, so the
promise held and both runs resolved it correctly. The finding underneath is
that the article's own last observation was a part-day: the viewer refuses to
plot the unfinished day and `catalog.py` refuses to nominate it, but
`analysis.py`'s `until()` only checks that the day is present, not that it is
finished.

**Search still cannot find us, and the redirect is now the only way in.** Nine
queries across the two name-only runs, including the name in quotes, returned
nothing of ours; one engine said it "couldn't find any source for a project
called BTC_pulse". Both runs got in through the `bitcoin-charts` redirect stub,
which is indexed where the new site is not and carries the string `BTC_pulse`
in its own markup. `https://mihaipopescu1985.github.io/` is a 404. Both runs
said prior knowledge of the old repository was what made them trust that hit --
**the one place in the spike where contamination changed an outcome and not
just a route.** 10.9.

### What 10.7 opened

| # | Step | Status | Notes |
|---|---|---|---|
| 10.11 | The conventions are readable without running a script | DONE 2026-12-19 | The measured half, which cost two runs the answer: `articles/index.json` now carries each article's `question_note` beside its `results`, and `llms.txt` says what the note is for -- where an article pre-registers what would have counted as an answer, and where a figure's window, denominator and annualisation are stated in words. Held by a test in both directions, like the results link. **The viewer half is open**: the estimator and scale 10.8 wrote still sit in `units.js` and `series.js`, which are JavaScript, and the served pages are shells -- a reader who does not run scripts cannot reach them. Publishing them as data is a decision, not a cleanup, so it is left to be taken |
| 10.12 | An analysis refuses a day that is still being written | DONE 2026-12-19 | Loader v2 in `articles/_template`: `until` refuses the dataset's own final row, because a day the data has not moved past is a day that may still be in progress. The docstring had claimed "the last complete day" all along without checking it. The published article predates this and is frozen, so it keeps the part-day it rested on; what changed is what the next article copies. Tested in a new `_template/test_loader.py` that runs unconditionally -- `test_analysis.py` skips itself until an analysis has been run, so a guard tested only there would have been absent exactly when it mattered |
| 10.13 | The day's transaction count is published, not inferred | DONE 2026-12-19 | Not a new column, and not a fourth file: the catalogue now states that the eight bands are exhaustive and do not overlap, each beginning where the last ended, so a row's counts add up to that day's transactions. Every run in 10.7 summed the bands and every run said, correctly, that it was inferring. The sentence turns the inference into a read, and a test parses the published bounds and fails on a gap or an overlap, so the claim cannot outlive the thing it describes |


## Phase 11 — Discovery

Phase 10 made the data usable by a reader who is not a person. It did not make
it findable, and measured twice that it is not: eight web searches in 10.1 and
nine in 10.7 returned no page of ours, one engine answering that it "couldn't
find any source for a project called BTC_pulse". Both spikes got in through the
same door, and it is not one we built -- the `bitcoin-charts` redirect stub,
indexed because the old site once was, carrying the string `BTC_pulse` in its
own markup. **A dead predecessor is currently the only search route into this
project.**

Underneath that sits a fault that would waste any amount of indexing. An
article page is a shell: `article.html?a=<slug>` serves 115 characters of
visible text and fetches its Markdown with JavaScript, and most crawlers --
AI crawlers in particular -- do not run scripts. Our best content is invisible
to exactly the readers this phase is about reaching. The datasets and the
catalogue are plain files and were never affected; the root page was fixed in
10.5 by writing its dataset list into the markup, which is the same lesson
arriving early.

So the order here is not the order discovery is usually taught in. Repair the
one route that exists, then make the content worth arriving at, then ask to be
indexed -- because a sitemap submitted for pages a crawler reads as empty buys
nothing.

| # | Step | Status | Notes |
|---|---|---|---|
| 11.1 | The old site redirects instead of 404ing | DONE 2026-12-20 | Named for three pages and it was **twenty-five**: the three dataset pages, `safe.html`, the blog index and **nineteen of the twenty-one old posts**, all returning 404 with a redirect body -- which a browser follows and a crawler records as a dead link. Only `index.html` and one post had ever been given a redirect. The cause was one line: `_config.yml` excludes `*.md` and `**/*.md`, so every Markdown page was dropped from the build and nothing existed at the URLs the old permalinks named; requests fell through to `404.html`, which happens to be a redirect. Fixed in the other repository with GitHub Copilot, working on GitHub with no clone, against a brief written from the live site and the repository tree rather than from memory: plain `.html` files at the built paths, additive, no plugin and no change to `_config.yml`. Verified from here -- **25 of 25 return 200**, each with its `rel="canonical"`. This matters more than its size suggests: 10.9 measured that the old stub is the only search route into the project, so these were the pages holding what little indexing exists |
| 11.1a | The dataset redirects land on the right entry | DONE 2026-12-22 | The catalogue's panels became addressable on 2026-12-20 -- each takes its id from its file name, so `daily_price.json` answers at `#daily_price` -- but the three redirect pages still point at the catalogue as a whole. One fragment per file, and note that the third is not the plural the old page used: `daily_tx_sizes.html` goes to `#daily_tx_size`. The redirects are correct without this; it only decides where a reader lands. **Done 2026-12-22**, in the other repository with GitHub Copilot, against a brief written from the three files as they stood rather than from memory -- they were byte for byte identical to each other, so the brief could quote the two lines to change and say that everything else stays. **The fragment goes in the `meta refresh` and the visible link, and not in the `rel="canonical"`**, which is a correction to this row as it was written: Google's canonicalization page says not to name a fragment as canonical, so putting one there buys nothing and can cost the annotation. The canonical names the page and the refresh decides where the reader lands; they are different jobs. Verified live: three pages, 200 each, the fragment twice and the canonical bare in every one. Worth more once 11.4 reaches `main`, because the catalogue's ids are then in the markup and the browser does the scrolling instead of the page scrolling to its own anchor after loading |
| 11.2 | Spike: static article HTML from the viewer's own modules | DONE 2026-12-20 | **Works under conditions.** An offline script under Node ran the four steps `article-page.js` runs -- `render` from `article-results.js`, `marked.parse`, `pinLinks`, `chartBlocks`, `methodBlocks` -- and produced both published articles whole. Checked against the pages a browser renders: **one differing run of words in each, and the same cause both times**, with every one of the pilot's 91 citations resolved to the text the page shows. The output already carries what a crawler needs: the full prose, five `<details class="method">` closed by default, a `<figure>` per chart with its caption as text and an `aria-label`, the pinned *See it on the dashboard* link where the chart is of the datasets, and **no `<script>` at all**. No second renderer is needed and the citation grammar stays in one place. The three conditions are below |
| 11.2a | Spike: presentation mode on a page rendered offline | DONE 2026-12-20 | **Works, and cheaply.** Nothing in `article-stage.js` changed; the spike was forty lines of glue. The crux expected -- that `article-beats.js` reads the Markdown a static page no longer has at runtime -- dissolved on reading: `deriveBeats` is pure, with no DOM reference, and `mountStage` already takes `beats` as an argument. The stage never read the Markdown, the page did. Proved on a page whose prose was rendered offline and whose beats were embedded as JSON: mounts, steps, `2 / 6` draws its chart, both 16x9 and 9x16, controls wired. **So presentation mode is kept**, and the decision to drop it is not needed. One condition found, and it is not about the stage: `echartsReady(src = "lib/echarts.min.js")` resolves against the document, so it is right from `viewer/` and 404s from any other depth -- which 11.3 must fix anyway, since an article at `articles/<slug>/` sits somewhere else. The stage also still fetches `results.json` at run time, which is fair: it is opt-in behind `?present=` |
| 11.3 | An article is a file in its own folder | DONE 2026-12-22 | Rewritten 2026-12-20, smaller than it was. The generated page is **the** article at `articles/<slug>/index.html`, not a second copy beside `article.html?a=<slug>` -- which is what three of this row's four open questions were about, so they stop being asked rather than get answered. The folder already holds `analysis.py`, `results.json`, `QUESTION.md` and `requirements.txt`, all served; the URL is a 404 today. Putting the page there makes an article's address the place that holds its working. The modules are not deleted, they move: 11.2 ran all of them under Node. Only `article-page.js`'s DOM wiring goes, which is the 269 lines that broke on 2026-12-20. **The sentences the wiring composed are pure, done 2026-12-20.** The spike's one difference per article was the provenance line, written in `article-page.js` where nothing offline could reach it; the byline was the same shape of thing. Both now live in `articles.js` as `bylineOf` and `provenanceOf`, the byline returned as parts -- `text`, `strong`, `code`, `link` -- because one consumer appends nodes and the other writes a string, and the words are what must not differ between them. Checked by mounting both published articles at this commit and at the one before and diffing what the page says about itself: byline, its links and footnote identical, both provenance branches covered. Worth recording why that check was needed -- reinstating three breaks (the stop after the commit, the host's name, the draft's emphasis) left all 47 article-page tests passing, so that suite matches its sentences loosely and could not have been the proof. The new tests pin those three. **The links an article writes travel too, done 2026-12-20.** The fetches were resolved absolutely against the module; a link cannot be, because it is committed into a file served from `/BTC_pulse/` on Pages and from `/` locally, so it stays relative and the page holding it says where it is: `VIEWER_FROM_ARTICLE` threaded through `bylineOf`, `pinnedHref`, `pinLinks` and `dashboardLink`, defaulting to the viewer's own depth. The failure this avoids is not a broken link -- `index.html` from `articles/<slug>/` is that article, so every "see it on the dashboard" would have handed the reader back the page they were on, with a query it ignores and nothing reporting anything. One bug found while threading it: a link that already named its own `data=` commit was returned untouched, which was right when every page sat in `viewer/` and would have left exactly those links pointing at the article. The tests resolve each link against the page it was written into, site root included, rather than comparing strings; all four guards were probed by breaking them. The viewer's own depth is byte for byte what it was, checked on both published articles against the commit before. **The generator is written, done 2026-12-20**, in `publish/articles.mjs` -- a new top-level folder, chosen over `viewer/tools/` so that "the viewer has no build step" keeps its plain reading: nothing the viewer serves is compiled, and this imports those same modules without a browser attached. It derives the page from `viewer/article.html` rather than holding a copy of the shell, so the site header is shared by construction, and strips the shell's own module -- handed no `?a=`, it wrote "Not found" over a title that was already right, which is what the first render showed. All six articles generate, drafts included. Checked against the live page word for word: `are-daily-returns-random` 2451 words identical, `how-to-check-a-number` one word different, `2026-12-19` against `2026-12-16`, which is the design and not a fault. **The datasets are read at the article's own commit**, from this repository's history with `git show`, with the clock pinned to that commit's date: a caption names a date range, and drawn from live data it would stop being true within the hour and fail the test every time the sync ran. That case made `provenanceOf` learn a third sentence, because the old one claimed a page was reading data and naming the host serving it, and a frozen page does neither. Regenerating twice gives the same bytes. The test regenerates every page and fails on the first differing byte, probed three ways -- a word edited in a page, the prose changed under it, a results figure nudged. **The figures draw, done 2026-12-20.** `viewer/article-live.js` is what a browser adds to an article that is already written: it assembles nothing, and if it never loads the article is still the article. The page hands it a JSON block of figure specifications and no sentence of its own. It also wires the theme switch, which the generated page carried as a dead button until now, because `installTheme` only ever ran from a page's module. **The figures an article measured itself draw; a chart of the datasets does not yet.** Its rows are 474 kB for the one such figure here, far more than the chart draws after bucketing them, so handing a chart its own data is a split of `article-charts.js` into reducing and drawing -- the next commit, not a line in this one. Until then that figure keeps its caption, which is where its claim was anyway. Probing turned up the failure worth having: with the generator listing a figure the page has no rows for, the module threw and left **every** figure undrawn, so it now draws what it has sources for and a bad list costs one figure instead of the article. Checked in a browser: five figures drawn light and dark, the dark ones in dark-mode colours, which is the lazy option resolving tokens at run time end to end. At 400px the figure is clipped -- identically on the old page, 434px canvas on both, and already an idea below. **A figure carries the data it draws, done 2026-12-20.** `article-charts.js` splits reducing from drawing: `datasetSeries` resolves the window and reduces, `datasetFigure` draws what came back, and `figureFor` is the two in a row, so every caption stayed byte for byte identical through the refactor. The generated page carries the reduced series -- 20 kB for the bands figure, against 474 kB of rows behind it and the 1.75 MB a live page fetches -- and `how-to-check-a-number` went from 9.0 kB to 29.6 kB and now draws. A chart of the article's own measurements carries nothing and still reads the `results.json` beside the page, because embedding that would be a second copy of a 194 kB file already sitting there, and would make every reader who only wants the prose pay for it. **The browser found what the tests did not**: a window nobody asked for is `from: null`, which means the same as not saying it until it is written out and read back, when it is a `from` that is not a day -- the page refused the figure and drew none of the article's others. Only stated keys are carried now, and a test reads every carried specification back. **It also left `how-to-check-a-number` saying something untrue**, and a second thing besides: its prose had that chart "drawn from the published datasets as they stand while you read" and said it "will look different next month", and reading it again turned up "the page looks the key up when you load it", which stopped being true when the generator started resolving citations offline. Rewritten outright under the pre-launch decision of 2026-12-17 rather than corrected -- no correction note, because nothing was corrected and nobody had read it. Same slug, so `llms.txt` keeps its link. Still needed:  `article.html?a=<slug>` kept working, since `llms.txt` names it; `articleUrl()` pointing at the folder; ~~the document-relative paths 11.2a found~~ **partly done 2026-12-20**: `echartsReady` now resolves its default against the module rather than the page, proved on a page a directory up from `viewer/` where it used to 404. `DATASETS` followed, and with it `catalog.json`: `data.js` now exports `DATA_ROOT` and `datasetUrl`, resolved against the module, because the address of the data is a property of where the data is and not of which page is asking. The test stubs that spelled `../datasets/...` out now key off `DATASETS` instead -- a stub that types the address itself is a second copy of it, free to stay right while the module moves, which is exactly what this row is about. What is left of the family is `../articles/` in `article-page.js` and `articles-page.js`, and most of that dies with the wiring this row replaces, since an article's `results.json` will sit beside its page; ~~and `captionFor`~~ **done 2026-12-20**: splitting what a figure says from what it is drawn in needed no new function, only laziness. `option` is a getter everywhere in `article-charts.js`, and `chartBlocks` stops building one it never used -- `article-page.js` has always rebuilt from the spec at the width the column turned out to have. Asking for `about` now reads no design token, so the generator needs no browser and no pretend one: both articles generate **byte for byte what they did with the shim, with no DOM stub at all**. Two tests in a file that stubs nothing hold the split in place, one of them asserting that the drawing still does need a browser,  **Closed 2026-12-22: the folder is the address.** `articleUrl` names it, so the listing -- the only place the site learns an article exists -- sends a reader to the page that *is* the article rather than to the shell that assembles one. `llms.txt` follows, and that part was measured rather than argued: fetched with no scripts run, the shell serves 20 words and the folder serves 2,532, so the file written for readers that run nothing was handing them the empty one. `article.html?a=<slug>` is untouched and still answers, now as a second address that nothing of ours points at. The test resolves the listing's link the way a browser does and checks the file it lands on, which a hardcoded path would not: breaking the depth fails it, while the pages' own existence stays guarded where the pages are generated |
| 11.4 | `datagen` writes the catalogue page | DONE 2026-12-22 | Resolved 2026-12-20 by asking who owns the document rather than how to stop it going stale. The catalogue describes data that moves hourly, and its author already exists: `datagen` writes `catalog.json` beside the data on every run. If it writes the page too, the hourly sync regenerates and commits it like everything else `datagen` writes -- no drift, no staleness decision, no special case, and the three ways out this row used to list are not needed. One wrinkle: `ops/sync.sh` stops when anything outside `datasets/` has changed, so either the page lives there or the guard learns one path. **Done 2026-12-22, and the guard learned the path** -- moving the page would have cost the address, which the nav of five pages, `llms.txt` and twenty-five redirect pages in the other repository all name, against one line in a script. `datagen/src/catalog_page.py` writes `viewer/catalog.html` from the catalogue it has just written, so the page cannot describe data that is no longer there even for a moment; `viewer/catalog-page.js` is deleted, because a document has one renderer and keeping the browser's would be two. The site header is **lifted from the dashboard rather than copied**, so a nav entry added there arrives here: probed by adding one, which failed the regenerate test until the page was written again. What the page gains beyond being legible to a reader that runs nothing: `#daily_price` now scrolls natively -- measured at 3,825px with the panel 16px from the top, which is the `scroll-margin-top` the CSS asks for -- where a page drawn after load had to scroll itself, which is the hack that is now deleted and the thing 11.1a depends on. Checked against the page it replaces by screenshotting both at 1280x2400: **identical to the pixel apart from the one sentence that was reworded**, because the page is no longer read from the catalogue but written from it. The sync publishes `datasets` and this one path, from a single list both the guard and the commit read |
| 11.5 | The account root is not a 404 | DONE 2026-12-22 | `https://mihaipopescu1985.github.io/` returned 404, so trimming the URL -- the first thing a person does with a link that looks suspicious, and a thing crawlers do as a matter of course -- answered that this host is nothing. It is also the only place a `robots.txt` for this host can live, since engines read it from the host root and ignore one under `/BTC_pulse/`. Both needed a repository named `MihaiPopescu1985.github.io`, which did not exist under either spelling (checked 2026-12-19, 2026-12-20) and which the maintainer created on 2026-12-22. Four files, prepared here and pushed by the maintainer: the page, `robots.txt`, a README saying what the repository is for, and `.nojekyll` -- that last one because 11.1's cause was Jekyll silently dropping files from a build. **The page states no licence terms and lists no datasets, deliberately**: it is served from another repository, so no test of this one can reach a word of it, and anything said there twice would be said once without a guard. It points at the catalogue, which is tested, and stops -- 281 words to a reader that runs nothing, no script, no cookie, no request to anywhere. One fault found before it was published, by looking at it rather than at the markup: the repository URL written out as text is one long word and ran out of its panel at 400px. **What `robots.txt` buys is narrow and worth saying**: its absence already allowed every crawler everything, AI crawlers included, so the file grants nothing new. The `Sitemap:` line is the point, and 11.6 is what it names. It also governs the whole host, `/bitcoin-charts/` included, whose redirects are still the oldest indexed route into the project -- a `Disallow` written here with only the root page in mind would cut that route, so the file says so in a comment. Checked live after publishing: the page and `robots.txt` are served byte for byte as prepared, the `Sitemap:` line resolves to the sitemap byte for byte as committed, and every one of its five URLs answers 200 carrying its prose -- 354, 1,713, 628, 1,206 and 2,450 words to a reader that runs nothing. `/BTC_pulse/` is undisturbed, as a project page under a user site is |
| 11.6 | `sitemap.xml` | DONE 2026-12-22 | Written by `publish/sitemap.mjs`, beside the article generator and on the same bargain: generated offline, committed, and held to its sources by a test that regenerates it and fails on the first differing byte. It imports the viewer's own `readIndex` and `articleUrl`, so it lists what the site lists, in the site's order, at the site's addresses; an address typed here would be free to stay right while the site moved, which is the one failure a sitemap is worst at having. Five URLs: the front door, the catalogue, `llms.txt`, and each published article at its folder. **What it leaves out was measured rather than preferred** -- to a reader that runs nothing the dashboard is 254 words with every figure a dash, against 354 on the front door, 1,713 on the catalogue and 2,450 in the pilot, so listing it would ask a crawler to index a page about nothing, which is the fault this phase opened by. Nothing is hidden by the omission: the front door links the dashboard, the listing and the explorer in its own markup, and a sitemap is a hint about what to index and not a gate on what may be crawled. A test draws that line as a number, between 254 and 354, so adding a page here means first making it say something. **`lastmod` is on the articles alone, which corrects this row as written**: a date from git cannot be held by a regeneration test, because the generator runs before the commit it is part of; a date for the catalogue page cannot be held at all, because the hourly sync rewrites it. An article's day is the exception and is stated -- see the decision below. Checked against the protocol offline rather than against a validator, and saying so: well formed, the 0.9 namespace, 5 URLs of 50,000, 660 bytes of 50 MB, every child element allowed and in order, every date a W3C day. All five URLs answer 200 on the local server; every guard was probed by breaking it, including a draft listed, an article dropped and the dashboard added. **Submitting it is the maintainer's step**, in Search Console and Bing -- and not before this phase's pull request reaches `main`, which when this was written it had not: the two article folders it names returned 404 there. It landed the same day, and all five URLs now answer with their prose. Until 11.5 gives the host root a `robots.txt` with a `Sitemap:` line, that submission is the only thing that will find this file |
| 11.7 | schema.org `Dataset` markup | DONE 2026-12-22 | Three `Dataset` blocks on the catalogue page, one inside each panel, written by `datagen` from the catalogue the prose is written from -- so the markup cannot come to describe a coverage, a column or a licence the page beside it has stopped claiming. `variableMeasured` carries every column with its unit, which the catalogue already held and nothing else had a use for. The catalogue gained `keywords` first, three lists rather than one shared list with additions: a shared list would have to say something true of all three, and both obvious candidates are false of the price, which is not on the chain and is not open data. **Two properties are absent and both absences are the content of this row.** The price series carries no `license`, because `license` is read by a machine as a grant and there is no honest value -- "NOASSERTION" is not a licence and naming Binance's terms would read as this project licensing under them -- so the exact wording of 10.2 goes in `description` instead, where it is the sentence the prose, `llms.txt` and the front door all carry, and a test fails if a licence ever appears. And one distribution is offered rather than two: the pinned URL is a shape with `{commit}` in it rather than an address, and `contentUrl` is a download link, so a template there is a 404 -- nothing here can fill it in either, running as it does before the commit it is about to be part of, which is the same reason 11.6 states no `lastmod` from git. `@id` carries the panel's fragment and `url` does not: the id tells three datasets on one page apart, the url is the page describing them, and a fragment is what a canonical may never carry. **The page's own test found the one real fault**, which is the sort worth recording: a dataset with no days became `"temporalCoverage": "None/None"` where the prose says "no days yet", so it now states nothing -- a vocabulary with no word for not knowing yet should use none. **Canonicals followed**, which 11.3 deferred to exactly here. Relative rather than absolute, against Google's preference, because the site is served from `/` locally and `/BTC_pulse/` on the host and one that is right in the first is wrong in the second; a canonical that is wrong is worse than none. They earn their place unevenly and that is the point -- every shared dashboard window is a different URL for one page, an article answers at two addresses, `/` and `/index.html` are two spellings of a third -- and none of that is a fault to fix, because a reader's URL is not broken for tidiness. The shell is the one page that cannot say it in markup, one file serving every article with the slug in the query, so `article-page.js` says it where the slug is known; checked in a browser and not only against the stub. **An article states itself too**: a `WebPage` whose `mainEntity` is the `Article`, because `reviewedBy` belongs to the page somebody checked and `author` to the work somebody wrote. Drafts carry none, the line 11.6 already drew, and a draft is refused rather than skipped. The author is plain text -- see the decision below. No `dateModified`, for the `lastmod` reason again. No `isBasedOn` naming the datasets: the pinned URLs at an article's own commit are real addresses, but which of the three files an analysis read is recorded nowhere a generator can check, and naming all three would be a claim nothing could verify. Checked against the type definitions offline and the row says which: every property against `Dataset`, `DataDownload`, `PropertyValue`, `DataCatalog`, `WebPage`, `WebSite`, `Article` and `Person`, both required fields, description lengths, ISO 8601 intervals, headline lengths and absolute URLs, plus the three `contentUrl`s fetched, which answer 200 as the `application/json` they declare. Not against a validator: the Rich Results Test is a browser tool, and the only way to run it is to hand an outside service the page, which is worth doing on the live URL and is a person's job. `sameAs` waits for 11.8, as this row always said |
| 11.8 | Hugging Face and Zenodo, with a DOI | DONE 2026-12-22 | Prepared here and uploaded by the maintainer, which is the division this row was written around and it held: nothing in this repository can reach either host. `publish/huggingface.mjs` builds a folder from a named commit with `git show`, so the copy is one commit of the repository rather than whatever was in the working tree, and the card says which. **The price series does not go**, and that is the claim the fourteen tests are mostly about: a card offering `license: cc0-1.0` over a copy of Binance's data would be this project granting rights it does not hold, and by the time it is wrong it is indexed, mirrored and downloaded. CSVs go beside the published JSON because neither published file loads as it stands -- an object keyed by day, and an array whose first element is a header row -- and the dataset viewer now reads both: `preview`, `viewer`, `search`, `filter` and `statistics` all true, no split failed. **Zenodo records one licence and this repository has three positions**, so `.zenodo.json` states `mit`, which grants least: nothing in the archive is then offered on easier terms than it really carries, and the description gives the other two with the price sentence verbatim. Checked against the live record rather than assumed -- Zenodo took the title, creators, keywords, access and that description exactly as written. **Two faults, both found by looking at what was really there.** The folder put the published files in an `original/` subfolder and they arrived flat, leaving the card describing a layout that was not there; the layout went rather than the card, because a shape that only survives if whoever uploads it is careful is a claim nothing checks. And a card may now only pin a commit that is on a remote branch, since every link in it is pinned and a commit only one checkout has resolves for nobody -- measured rather than assumed, because both hosts do serve a commit that exists only on `dev`. **What the catalogue gained**: an `archive` DOI at the top and a `mirrors` list per dataset, empty for the price by the same licence fact that withholds it, so the markup's `sameAs` and the prose's "Also on Hugging Face" are one statement generated from one place. The DOI sits on the `DataCatalog` and never on a `Dataset`, which closes the `sameAs` 11.7 deferred to here. `CITATION.cff` and the README name the DOI that covers every release; neither records a version, for the reason neither records a commit |
| 11.9 | Curated lists | DONE 2026-12-22 | Prepared in `publish/listings/`, one file per list in that list's own format, with the pull requests left to the maintainer as this row said. **Checking that a list is maintained turned out to be the row's real work, and it changed the answer.** `awesome-public-datasets`, which this row was planned around, has 81,142 stars and commits every day and has merged nothing since 2021-03-11: every recent commit is one account writing "Update README sha:", and the oldest open pull requests are from 2016. Stars and a fresh `pushed_at` say nothing about whether a list takes contributions, so the measurement used here is the date of the last *merged* pull request, and `listings/README.md` records it for seven lists so the next person does not repeat the search. Two were drafted: `igorbarinov/awesome-bitcoin`, which merged four entries on 2026-12-18, into its Blockchain dump section, which is where a thing that turns block files into data belongs; and `wilsonfreitas/awesome-quant`, which merged on 2026-11-14 and whose Market Data section already carries dated, documented series of this shape. `jdorfman/awesome-json-datasets` is archived, and `public-apis` is alive but lists APIs rather than datasets. The quant list enforces its format with two workflows and requires an evidence block under five headings, so the draft carries the whole pull request body and not only the line. **The drafts are tested**, which a draft for another repository might not seem to deserve: they are the only text here written for a page nobody here can edit, and an entry offering "CC0 Bitcoin data" would be this project licensing Binance's series on a page a commit cannot correct. Each entry is held to its list's parser, to an address the catalogue says this project publishes, and to the exact price terms if it names that series at all -- probed by breaking each. What remains is two pull requests and, when one merges, the date in this row |
| 11.10 | How we know if we are found | DONE 2026-12-23 | `discovery/README.md`: the six measures the row names, the nine queries written down, and the baseline taken today. **The measurement reproduces 10.7's finding exactly, three days after the phase meant to fix it: not one of the nine queries returned a page under `/BTC_pulse/`, and five of the nine returned the retired `bitcoin-charts` site instead** -- `/safe` three times, and the 2024-01-15 "welcome to btc pulse" post as the top result for the owner's own name. A `site:` probe returned no page from the host at all, one engine saying it may not be indexed. So a dead predecessor is still the only search route in; what 11.1 changed is where it leads, since those pages now carry a meta refresh and a `rel="canonical"` to the new front door rather than 404ing. **The absence was checked for a cause at our end before being recorded as time**, which is the half of this row that could have found a defect and did not: `robots.txt` answers 200 at the host root and allows everything, the sitemap answers 200 and all five URLs it lists answer 200, and the description, topics and homepage field are set. Every lever here is pulled; what is left is the two submissions only the maintainer can make, and waiting. **The nine queries are frozen and that is the point of the file.** 10.7 recorded its count and its verdict but not its strings, so the two runs are comparable as counts and not query by query -- the omission is written down rather than backdated over, and is most of why this folder exists. A test holds the list at nine, holds every run to stating all six measures, and refuses a measure that is blank or a bare dash, because "not registered" and nought are different readings and a gap reads as the second. **One probe found a hole and it took a second guard to close**: the Zenodo id in an API address can drift with nothing noticing, and which version a concept DOI resolves to is not knowable offline -- so a run now records the concept DOI the API answered with, and the test holds that against the catalogue's archive. Nine of ten probes bit exactly one test; that tenth bit nothing until the guard was added. A new finding the row was not looking for: **the name is crowded** -- six unrelated things called some arrangement of the same two words, two of which did not exist when 10.9 looked, several outranking anything of ours. Nothing proposes renaming, but it sets a floor on what the name alone can do and is why the file does not measure only searches. Hugging Face and Zenodo both answer nought, one day old, which measures nothing yet and is recorded so the first non-zero has something to be a change from. Next run due about 2027-01-23 |


### What 11.2 found

Three conditions, none of them a reason to stop, and each one a decision 11.3
has to take rather than discover.

**The modules are not all DOM-free.** `article-charts.js` is, but it calls
`figureFor`, which reaches `plots.js` to read the design tokens -- and CSS
`var()` with `light-dark()` resolves only against a live element. A static page
draws no canvas and never uses those colours, but they are built into the same
object the caption comes back in, so the generator has to answer. Twenty lines
that read `viewer/tokens.css` and take the light value did it, which is honest
rather than inventing colours. The alternative is separating what a figure
*says* from what it is *drawn in*, which is a change to shared code and a
larger job than this spike.

**One sentence of an article's prose is not in the modules.** The note that
says which commit the figures were computed from is composed in
`article-page.js` itself. That is the single differing run in both
comparisons, and it is also the sentence a reader most needs. It should be
lifted into a pure function the page and the generator both call, rather than
typed a second time -- the same reason the renderer is reused at all.

**A dataset chart's caption is not frozen, and the article is.** The page loads
the datasets live, so the caption of the one chart in `how-to-check-a-number`
reads "2009-01-03 to 2026-12-19" -- a date that moves every hour as the sync
publishes. A committed static page would therefore drift within the hour and
fail its own drift test, which is 11.4's problem arriving in the articles as
well as the catalogue. The article's own dashboard link already names the
commit it was written against; pinning the loader to that commit makes the page
as frozen as the article is.

What the spike did not produce is the table of a chart's values. The numbers
are in the built option, so they are reachable, but lifting them out is new
code rather than reuse, and it is 11.3's to decide.

## Phase 12 — Smaller databases that also know what was spent

The per-file databases hold blocks, transactions and outputs: who received, and
how much. They cannot say who spent, how old a coin was, or what fee was paid.
This phase rebuilds them from the `.dat` files, once, in a layout that takes
half the room for the same content and uses what it saves on spent coins.

**The budget** is the rule in `GUIDELINES.md`: all the databases together stay
smaller than the `blk*.dat` files they were built from. Measured 2026-12-25 on
files 500, 1985, 4300 and 5800, scaled to all 5,938, and the line with every
spent coin measured again by 12.3 on 24 files:

| | Size |
|---|---|
| `blk*.dat`, the limit | 793 GB |
| today: blocks, transactions, outputs | 668 GB |
| the same content in the new layout | about 380 GB |
| with every spent coin and the new fields | 665 GB, give or take 26 (12.3) |
| with an index on the output a coin came from | about 835 GB, over the limit |

**The layout.** A transaction and a block get a number that is local to their
file, and every other table refers to the number instead of repeating a 32-byte
hash. A trial copy of file 1985 went from 116 MB to 56 MB with all 685,690
outputs identical, looked outputs up by hash as fast as before, and summed
amounts per block three times faster.

| Table | Holds |
|---|---|
| `block` | id, hash, previous hash, time, difficulty bits, size, coinbase message, whether its undo data has been read |
| `tx` | id, block id, hash, size, weight |
| `out` | tx id, position, amount, script |
| `spent` | tx id, input position, the output it was (hash and position), amount, script, height created, whether it was a mining reward |

**What is stored, and what is not.** Scripts are stored and addresses are
derived when read (`datagen.addresses`): an address is one script spelled
longer, so storing it costs room and finds no reuse the script does not. A
script that only carries data (`OP_RETURN`) is stored as `NULL`, with its amount.
Signatures and witness data are left in the `.dat` files. There is no table of
unspent coins, because it is `out` less `spent` and the node keeps one.

**The rebuild never writes to the old databases.** The new ones are built in a
directory of their own, the drive has room for both, and the hourly sync goes
on using the old ones until 12.9.

| # | Step | Status | Notes |
|---|---|---|---|
| 12.1 | A truncated block file is an error, not an endless loop | DONE 2026-12-25 | `get_compact_size` does not check for the end of the file, so a cut-off file spins for ever and `make test` never finishes. First, because an unattended rebuild over 5,938 files cannot rest on a crawler that may hang. Same step: an output the crawler cannot write is an error too; today a full disk shortens it silently |
| 12.2 | The crawler's SQL carries the new fields | DONE 2026-12-25 | Behind `--details`: difficulty bits, block size, transaction size and weight, the coinbase message, and which blocks had undo data. Weight was not in the plan and is what a fee rate is quoted against. Opt-in rather than re-baselined, because the loader stops on a column its tables lack, and today's tables are in use until 12.9. The crawler goes on printing hashes and does not learn about ids, which belong to whoever stores them |
| 12.3 | Spike: how to load it, and how long the whole chain takes | DONE 2026-12-25 | **Works, within the budget.** 24 files spread evenly over the chain, none failed: 84% of the `blk*.dat` size, 665 GB for all of it, which is what the present databases take without any spent coins. Single files run from 69% to 104%. **Loading:** ids given out in Python and written with `executemany`, against staging tables in the `sqlite3` command: identical databases value by value, 32 s against 35 s and 21 s against 27 s, in less memory. The earlier measurement that ruled the module out was of statements as text. **Time:** 62, 32 and 22 hours for the chain at one, two and four files at a time, from cold files with the node running. **Heat:** the NVMe drive stayed at 54 °C or below, but the processor reached 89, 95 and 97 °C, and the thermal guard only looks at the drive. The crawler alone took 20 s of a 32 s file. **Measured again after 12.3a**, on 14 other files: 15 and 13 hours at two and four at a time, so a second pair of files now buys little, and still 95 and 96 °C |
| 12.3a | The crawler reads a file once | DONE 2026-12-25 | It stepped back after every length to read it again for the hash, and each step made the stream refill its buffer: 13.6 GB read in the first four seconds of a 133 MB file. The bytes are now kept as they are read. File 1985 went from 9.1 s to 0.9 s with the same output, and a test counts the bytes read. A GPU was considered and would not have helped: only hashing suits one, and that was about half a second of the nine |
| 12.4 | The new schema and loader in `datagen` | DONE 2026-12-25 | `block_database.py`, beside the present loader until 12.6 moves the readers. Files 0, 2837 and 5000 hold the same blocks, transactions and outputs as the present databases, value by value. Keeps today's rules: one transaction per file, loading the same file twice changes nothing, and a transaction hash belongs to the first block it was seen in, which `datagen/README.md` explains and the published totals rest on |
| 12.5 | Undo data that arrives late | DONE 2026-12-25 | The node writes a block's undo data when it connects the block, which can be after the next `.dat` file was started, so "the last file is done" is no longer enough to move on. A file is complete when every main-chain block in it but genesis has its undo data; until then it is read again. `chain_database.py` names those files, and a stale block is waited for only until its height settles. The orphans and ambiguous siblings the crawler reports are returned by the loader rather than fatal. Like the loader, it joins the pipeline in 12.6 |
| 12.6 | The daily aggregations read the new layout | DONE 2026-12-25 | `block_files.py` loads through `block_database.py`, and reads a file again while its undo data is missing. On files 0, 1200, 2837, 4100, 5000 and 5930 the day totals and the value bands are the ones the present databases recorded. `testkit` has `rev*.dat` files and checks every spent coin. **From here `dev` refuses the present databases**, so it must not reach `main` before 12.9: the hourly sync would stop, with nothing damaged |
| 12.7 | Build all of it beside the old databases | DONE 2026-12-26 | **Built: 638 GB, against 668 GB for the present databases and 793 GB of `blk*.dat`.** All 5,938 files, 981,592 blocks, and only the genesis block without undo data. The main chain and every per-file day total and value band equal the present ones. Loading took about 17 hours and the totals four and a half; it was stopped once, 26 files from the end, when the idle drive would not cool. `python -m datagen databases --at-once 2`, described in `datagen/README.md`. Tried on 11 real files: killed after 25 s and resumed, with the same day totals as the present databases; the processor reached 96 °C and the guard paused it four times. A new directory, chosen through `DATAGEN_DATABASE_DIR`. Several files at a time, resumable file by file, and stopped before the drive is full. Paused by the thermal guard, which has to watch the processor as well: 12.3 saw 95 °C and more within a minute at two files at a time, and this runs for the better part of a day. The node may stay up |
| 12.8 | Prove the new databases equal the old | DONE 2026-12-27 | **Equal, and the spent coins are right to the satoshi.** 981,592 blocks, 1.5 billion transactions and 4.07 billion outputs, 0 different; the newest file had grown since, and what both hold is the same. All 981,586 main-chain blocks keep the rules on money. 1.6 billion of the 3.6 billion spent coins were made in the file they were spent in, and equal their outputs. Outputs less spent coins leave 160,908,975 coins worth 20,129,726.06291405 BTC, which is what the node lists. 14 blocks equal `getblock` field by field. Both on-chain datasets are byte-identical through 2026-12-24. The lasting checks are `python -m datagen.verify_databases`. The plan was: Every file: the same blocks, transactions and outputs, value by value, except the data-only scripts. Every main-chain block: the coinbase may pay out at most the subsidy plus the fees, where the fees are the coins spent less the outputs of the other transactions, and no transaction may create more than it spent. That checks `spent` against rules of the chain rather than against our own code. A sample of blocks against the node's `getblock` with its spent coins. Then both on-chain datasets rebuilt and byte-identical over the settled days |
| 12.9 | Switch the hourly sync | DONE 2026-12-27 | The first sync on the new databases took 44 seconds and changed only the running day. The new folder is the default. Its databases were brought up to date in a minute, and its datasets are the published ones for every day but the running one. The only pause: stop the cron line, land the phase on `main`, point the sync at the new directory, run `ops/sync.sh --check` and one full sync, start the cron line. Going back is pointing it at the old directory and reverting the merge |
| 12.10 | Delete the old databases | TODO | After a week of clean hourly runs, so not before 2027-01-03, and only when the maintainer says so. 668 GB that take days to rebuild |

**Not in this phase:** new datasets. Coin age, fees and first spends each need
their own definition and their own question, and none can be computed before
12.8 has passed.

## Phase 13 — Indicators that measure something

The explorer offers 78 series and most of them came from habit: they are what
charting tools draw. This phase starts from the other end, with what we want to
know about a day, and keeps one indicator for each question. It comes before
Phase 14, because a prediction tried on 78 overlapping series cannot be judged.

**What an indicator is.** A measure of one property of a day, which

1. answers one question that can be written in plain words;
2. can be compared between years, so percent or a share and never dollars;
3. is known when that day ends, and uses no later day;
4. does not repeat another indicator.

Raw data is not an indicator. The price, the volume and the counts stay
available to draw, and are not judged by these four rules.

**Compared with its own past.** Every indicator has a value each day, and a
value says little alone. The second step is the same for all of them: on what
share of the 365 days before it was the value lower. A series that scores
itself against its past is this step and not another indicator. Weekends
differ from weekdays on the chain, so the amounts and counts there are a week's
total.

**What removes one is its meaning or its repetition, never its use for
predicting the price.** Finding out whether it predicts means comparing it with
the price, and a list chosen that way has picked its winners before the test.

### The questions

Accepted by the maintainer on 2026-12-30, with none added and none removed.
All of them are computed since 13.4. 13.1b found no better lengths, and 13.4 made them
whole weeks: 20 became 21 and 50 became 49.

| # | Question | Measured as | From |
|---|---|---|---|
| 1 | How much did the price change today? | close against the close before, percent | `r1` |
| 2 | How far did it travel during the day? | high against low, percent | `day_range` |
| 3 | How much of the day's rise was given back? | upper shadow, share of the day's range | `upper_wick_ratio` |
| 4 | How much of the day's fall was won back? | lower shadow, share of the day's range | `lower_wick_ratio` |
| 5 | Was more traded than usual? | volume against its 21-day mean; one exchange only | `relative_volume_21` |
| 6 | Where has the price gone this month? | change over 30 days, percent | `change_30` |
| 7 | Where has it gone over the longer run? | change over 200 days, percent | `change_200` |
| 8 | Did it go straight there or back and forth? | distance gained over distance travelled, 21 days | `ER_21` |
| 9 | How wild are the days lately? | spread of 21 daily changes | `vol_21` |
| 10 | Are the falls wilder than the rises? | squared changes below the average day as a share of all of them, each counted from that average, 21 days; a half is even | `wild_falls_21` |
| 11 | How far is it below its highest price of the last year? | percent, zero or below | `from_high_365` |
| 12 | How many days in a row has it gone the same way? | days, negative when falling | `run_length` |
| 13 | Does the direction keep changing? | share of the last 49 days that reversed | `switch_rate_49` |
| 14 | How much bitcoin moved? | total of the outputs, 7 days | `amount_7` |
| 15 | How many transactions were there? | sum of the eight bands, 7 days | `transactions_7` |
| 16 | What share of them were very large? | those of 1000 BTC or more, 7 days, percent | `large_share_7` |
| 17 | Is it expensive to use Bitcoin? | median fee rate of the day | `median_fee_rate` |
| 18 | Are coins being split or merged? | created less spent, as a share of both, 7 days, percent | `splitting_7` |
| 19 | Are the largest addresses gaining or losing? | 30-day change in the share of all bitcoin held by addresses with 1000+ BTC, points | `large_held_change_30` |
| 20 | Are more addresses holding bitcoin? | 30-day change in their number, percent | `addresses_change_30` |

**The measure of question 10 was replaced on 2026-12-30.** `falls_share_21` counted
the falls from zero, and 13.3 found that it mostly says which way the price went.
Three others were tried, the plainest first, and the rule was fixed before looking:
take the first that is below 0.7 alike with the change over the same 21 days, on
all the days and in both halves, and that repeats none of the other 19. "Alike" is
the measure of 13.3, on the same 2,693 days.

| Measure over 21 days | Highest of the three | |
|---|---|---|
| Falls counted from zero, as it was | 0.93 | |
| Largest fall against largest rise | 0.79 | Not taken |
| Average fall against average rise | 0.79 | Not taken |
| Counted from the average day | 0.62 | **Taken** |

It still goes partly with the direction: one very large day moves both. Its length
was not measured, because 13.1b measured the old one. That is for January 2028.

### How a length is chosen

Not guessed, and not chosen by the price that follows: that would pick the
winners before the test. **A length is good when the last days tell the most
about the same property in the days after.** For question 9 that is: how many
past days say best how wild the next 28 will be?

- **Measured:** the lengths behind questions 5, 8, 9, 10 and 13. Each has a
  property that can be compared with its own next 28 days.
- **Part of the question, so written down and not measured:** 6, 7, 11, 19 and
  20. "This month" is a month. For 6 and 7 the property is the change of the
  price, so measuring the best length would be predicting the price.
- **No length:** the others.

**Looked at again once a year**, in January and first in 2028, because the best length may
change. It is replaced only when another one is better by more than luck. The
whole series is then computed again with the new length and the change is dated,
so no line on a chart has two lengths in it.

### The 78 series of today, first draft

| Mark | Series | Why |
|---|---|---|
| Keep | `r1`, `upper_wick_ratio`, `lower_wick_ratio` | Each answers a question above |
| Replaced in 13.4 | `relative_volume_20`, `ER_20`, `vol_20`, `switch_rate_50`, `ONCHAIN_WHALE_SHARE` | The same at whole weeks: 21, 49 and 7 days. The share of large transactions is lower at weekends too |
| Raw, stays to be drawn | `open`, `high`, `low`, `close`, `volume`, `sma_5`, `sma_10`, `sma_20`, `sma_30`, `band_hi`, `band_lo`, `daily_amount`, the eight value bands | Data, or the price smoothed |
| Repeat, exactly | `RVR_20`, `RVR_50`, `RVR_200` | `TS_*` times a constant |
| Repeat, exactly | `ONCHAIN_AMOUNT_TOTAL`, `ONCHAIN_TX_WHALE`, `ONCHAIN_TX_MID` | `daily_amount` and the two highest bands under a second name |
| Repeat, exactly | `body_to_range_ratio`, `close_in_range` | Follow from the two shadows and the direction |
| Repeat, exactly | `volume_log1p`, `ONCHAIN_AMOUNT_LOG` | The same number on another scale, which the chart already offers |
| Repeat, nearly | `ewma_vol`, `parkinson_vol`, `garman_klass_vol`, `atr_pct` | Question 9 |
| Repeat, nearly | `TS_20`, `TS_50`, `TS_200`, `LR_20`, `LR_50`, `LR_200`, `R_3`, `R_7`, `R_14`, `dist_from_mean_vol_units` | Questions 6 and 7 at other lengths, or divided by question 9 |
| Repeat, nearly | `ER_50`, `ER_200` | Question 8 at other lengths |
| Repeat, nearly | `run_magnitude_up`, `run_magnitude_down`, `ONCHAIN_DOMINANCE`, `ONCHAIN_TX_SMALL` | Questions 12, 16 and 15 |
| Becomes part of another | `run_length_up`, `run_length_down`, `upside_semi_vol`, `downside_semi_vol` | Questions 12 and 10 |
| Misleading | `candle_body`, `candle_range`, `true_range`, `atr` | In dollars: the same candle was huge in 2017 and is ordinary now |
| Misleading | `ONCHAIN_AMOUNT_PCT`, `ONCHAIN_WHALE_TX_PCT`, `ONCHAIN_DOM_PCT` | One day against the day before, so the weekend is most of what they may show; 13.3 measures it |
| The comparison, not a measure | `volume_z`, `ONCHAIN_VOL_Z`, `ONCHAIN_DOM_Z`, `ONCHAIN_WHALE_SHARE_Z` | The second step above, done for four series |
| No question of its own yet | `return_accel`, `band_w`, `band_pos`, `time_since_local_high`, `time_since_local_low` | Each needs its question written in 13.1, or it goes |

A quick check on 2026-12-29, not a result: grouping the 56 price series whose
ranks correlate at 0.9 or more, in either direction, leaves 31 groups. 13.3
does it properly.

| # | Step | Status | Notes |
|---|---|---|---|
| 13.1 | Agree on the questions and the marks | DONE 2026-12-30 | The 20 questions are accepted, 2026-12-30. On the chain a week's total is used, agreed the same day, because weekends there differ from weekdays, and for the transactions the difference itself changed over the years: 13.1a |
| 13.1a | Article: are weekends quieter than the rest of the week? | DONE 2026-12-30 | `are-weekends-quieter`. Partly. On a weekend day 33% less bitcoin moves than on a weekday, the price travels 34% less and the fee rate is 26% lower. The number of transactions was lower at weekends until 2022, not after. So a week's total is the right choice for the chain: it holds both kinds of days, however they differ |
| 13.1b | Article: how many days back should an indicator look? | DONE 2026-12-30 | `how-many-days-back-should-an-indicator-look`. As in "How a length is chosen". **Measured 2026-12-30: no length changes.** Questions 5, 9 and 10 keep 21 days. For 8 and 13 no length was shown to say anything about the next 28 days, so 21 and 49 stay as a habit. In 13.4, 20 becomes 21 and 50 becomes 49, so that each length holds whole weeks. Before 13.4, which needs the lengths |
| 13.2 | Fees, coins and addresses join the explorer's table | DONE 2026-12-29 | 20 series, all raw data: the median fee rate and the fees, coins created and spent, and for each of the eight bands how many addresses are in it and what they hold. The table has 98 series now, and the marks above are about the 78 before. **Found:** one empty day in 2009 puts the value bands, the addresses and the fees on a linear axis for ever, because the scale is decided on a series' whole history. Fixed the same day: for a count or an amount, a day at zero is a gap on a log axis |
| 13.3 | Article: are any of these the same story? | DONE 2026-12-30 | `do-indicators-repeat-each-other`. **Measured 2026-12-30: no two of the 20 repeat each other, and two pairs are close.** Of the 55 older ones 26 repeat, 17 are close and 12 are something else. The falls' share is mostly the direction of the price: against the change over the same 21 days it is 0.92, so question 10 needs another look in 13.5. Was 9.6. The 20 indicators compared in pairs, and each of the 55 older ones with the 20, offline, by pinned libraries. Before 13.5, because the article describes the series as they are; it says nothing about the price that follows |
| 13.4 | The new indicators, and the comparison with the past | DONE 2026-12-30 | One function for the comparison, used by all: `viewer/features/past.js`, which the sentence about the fees uses too. A day without a whole year before it has no comparison, and a day with the same value counts half. All 20 indicators are there, beside the old ones, which stay until 13.5 because shared links name them. Each carries its question, in `viewer/features/questions.js`: the explorer shows it above the chart and in the list, and the filter finds it. A button draws any series against its past year, from 0 to 100, and travels in the link |
| 13.5 | The explorer offers the clean list | DONE 2026-12-30 | Question 10 has a new measure, 2026-12-30: see above. **Decided the same day:** a removed name leaves the list, but a shared link that names it still draws it, and the page says which series in the list is the most alike. 56 left: the 55 older ones and `falls_share_21`. The list has 59 names and the candles: the 20 indicators, and the data. The button "On-chain shape" went with them, because all it drew left |

## Phase 14 — Can the price be predicted?

A series of articles rather than one. "Predicted" has no meaning until somebody
says what, how far ahead, better than what, and on which days.

**What we can answer is narrower than the question.** The data here is the
daily price and what the chain records. Interest rates, news, other markets,
futures and what happens inside an exchange are not in it. So the question is
whether the price can be predicted *from its own past and from the chain*, and
a "no" is about that and nothing wider.

**A percentage of right answers is not enough to judge by.** Measured on the
3,420 daily changes from 2017-08-17 to 2026-12-28, as a guide for 14.1 and not
a published result:

- The price rose on 51% of the days, so "always up" is the rival and not a coin.
- Being right on the smallest 70% of the moves and wrong on the largest 30%
  loses about twice what it gains. The largest 10% of the days hold 36% of all
  the movement.
- With a cost of 0.2% to go in and out, which is an assumption, and equal skill
  on large and small days, about 54% is enough to break even day by day.
- Luck alone gives 48 to 52% on days, 46 to 54% on 488 separate weeks and 41 to
  59% on 114 separate months.

**So a prediction counts when** it beats the simple rules, by more than luck,
after costs, on days it was not made from. 14.1 turns that into numbers, and
every later article is held to them.

**The rules for all of them:** what counts as yes, no and undecided is written
before looking; the number of things tried is stated; every value used was
known on the day; and "no" is published like "yes".

| # | Step | Status | Notes |
|---|---|---|---|
| 14.1 | Article: what would count as predicting the price? | DONE 2026-12-29 | `what-counts-as-predicting-the-price`. A 70% chance of being right was enough in eight of nine cases, so no percentage is a bar by itself. Its five rules are what 14.2 to 14.6 are held to |
| 14.2 | Article: if we try a thousand useless indicators, how good does the best one look? | DONE 2026-12-29 | `how-good-can-a-useless-indicator-look`. At a cost of 0.1% the best of a thousand random indicators beat holding in every search, and typically fell behind it in the years after. From here an article that tries many things uses the bar for that many tries |
| 14.3 | Article: does the price move first, or the chain? | DONE 2026-12-30 | `does-the-price-move-first-or-the-chain`. **Measured 2026-12-30: open, for how far and for which way.** None of the 28 tests reached 0.1. 20 were shown to be small, among them all seven of the chain about which way the price goes, and 8 are open. The clearest links are on the same day. After 13.4. They can be related only because the chain follows the price |
| 14.4 | Article: does the chain add anything to a prediction made from the price alone? | DONE 2026-12-30 | `does-the-chain-add-anything-to-the-price`. **Measured 2026-12-30: no, for how far and for which way.** With the chain the error was 0.1% and 0.5% larger, and the ranges end at 0.7% and 0.6%, below the 1% that would matter. How much was traded on the market, which is not on the chain, made it 1.5% smaller for how far; that was not judged. All seven measures of 14.3 are used together, because the days are nearly the same as there and picking the best would be choosing after looking. After 14.3. Compared with the price-only prediction, not with nothing |
| 14.5 | Article: can the size of a move be predicted, if not its direction? | DONE 2026-12-30 | `can-the-size-of-a-move-be-predicted`. A little: a rule that looks at the last 14 days was right on 56.8% of 3,057 days, and saying "large" on weekdays and "small" on weekends on 57.4%. The rule was ahead in the first half of the days and the calendar in the second. Each seems to know something the other does not, so a rule that uses both is a candidate for 14.6 |
| 14.6 | A rule that is fixed, published, and scored every day after | WIP | Follows 14.5. The strongest test, since nobody can adjust it afterwards. The rule is below, accepted by the maintainer on 2026-12-30. The dataset is written: `daily_range_forecast.json`. It is on `main` since 2026-12-30, before the first scored day, Monday 2027-01-04. The dashboard shows the chance of the day and the score beside its two rivals. Left: the two decisions, after 2028-01-02 and after 2029-12-30, each with the test written below |
| 14.7 | A second fixed rule, scored beside the first | WIP | Proposed and accepted by the maintainer on 2026-12-30. It began as a rule that uses how much was traded, after the hint in 14.4. On past days the trade did not help, so the rule uses the price alone. It is below. The dataset is written: `daily_range_forecast_2.json`. It is on `main` since 2026-12-30, before the first scored day, Monday 2027-01-04. The dashboard shows its chance and its score beside the first rule. Left: the decision after 2029-12-30, with the test written below |

### The fixed rule of 14.6

**The question:** will the price travel further than usual today?

**How far a day travels** is its highest price against its lowest, as
`ln(high / low)`. 14.5 used the change from close to close. A day can travel far
and close where it began, so the distance says more about how wild it was, and
the past below shows that it can be told better. **Usual** is the median of the
last 364 days.

**The rule.** When a day ends, take the median distance of the last 14 days. If
it is above the usual one, the last two weeks were wild, and otherwise calm. The
rule then gives the next day a chance of travelling further than usual:

| The next day is | After two wild weeks | After two calm weeks |
|---|---|---|
| Monday to Friday | 75% | 41% |
| Saturday or Sunday | 45% | 14% |

These four numbers are how often it happened on the 3,058 days from 2018-08-16
to 2026-12-29. **They never change**, and neither does anything else here. A
better idea later is a second rule with a score of its own.

**Its rivals** are fixed on the same days: one chance for every day, 48%, and the
calendar alone, 56% for weekdays and 27% for weekends.

**The score** of a day is the squared distance between the chance and what
happened, 1 or 0 (the Brier score). Lower is better, and a chance of 75% that
comes true costs less than one of 55%. The share of days on the right side of
50% is shown beside it, because it is easier to read, and decides nothing.

**When it is judged.** On days that had not begun when the rule went live, from
the first Monday after, 2027-01-04. The days are cut into periods of 28, and the average gain
over the rival in each period is tested with `scipy.stats.ttest_1samp`, one-sided
at 5%:

| After | Compared with | If it is better by more than luck | If not |
|---|---|---|---|
| 364 days | one chance for every day | **It works** | Not shown to work |
| 1,092 days | the calendar | **The last two weeks add something** | Not shown to add anything |

The score is public every day, but only these two dates decide. Somebody who may
stop on any good day will always find one.

**How likely is it to pass, if the coming days are like the past?** Fixed on the
days before 2021-08-17 and scored on those after, in periods drawn again at
random: 88% for the first test and 78% for the second. There the rule was right
on 65% of the days and the calendar on 62%. A few months say almost nothing: the
first test would pass only half of the time after half a year.

**What was tried before choosing.** Close to close and high to low; the last 1,
3, 7, 14 and 28 days; and a fitted model with more inputs, for close to close
only. All on past days, which is allowed here because none of them is scored.

**Where it lives.** `datagen` writes it as a small dataset on every sync: the day,
the chance, and once the day is over what happened. A row's chance is never
written again, so the history of the file shows when it was made. The sync runs
hourly, so the chance for a day appears within its first hours, and uses only
the days before it. It comes from Binance's prices, so it carries that note and
not CC0.

**What it is not.** It does not say up or down, and it is not a way to earn money.

### The second fixed rule, 14.7

**Accepted by the maintainer on 2026-12-30.** Everything here was tried on past days, up to 2026-12-29. That is
allowed, as for 14.6, because none of them is scored.

**Trading was the idea, and it did not hold.** 14.4 saw that yesterday's trade made the
error 1.5% smaller for how far the price travels, with a prediction that was learned again
every 28 days. The question of 14.6 is another one, whether a day travels further than
usual. For that question trading was added to rules learned on the early days, and they
were scored on the days after:

| Learned on the days before | The error with trading | Days scored |
|---|---|---|
| 2020-08-17 | the same | 2,324 |
| 2021-08-17 | 1.1% larger | 1,960 |
| 2022-08-17 | 0.4% larger | 1,596 |
| 2023-08-17 | 0.6% larger | 1,204 |
| 2024-08-17 | 0.4% larger | 840 |

Other forms made no difference that luck could not: with the days of the week apart, when
learned again every 28 days, or in the table of 14.6 against the same weekday of the weeks
before, where it was worse. One check went the other way. Learned on the later days and
scored on those before 2021-08-17, trading made the error 0.6% smaller. So it may have said
something in the early years, and a rule for the coming days cannot count on that. **So a
rule with trading is not proposed.** It would most likely wait three years to say "not shown".

**What did hold is a finer use of the price alone.** The first rule asks only whether the
last 14 days were wild or calm. This one asks how wild, over three lengths.

**The question** is the one of 14.6: will the price travel further than usual today? The
distance, `ln(high / low)`, and the usual one, the median of the last 364 days, are the
same too.

**The rule.** For the last day, the last 7 days and the last 28 days, take the average of
`ln(distance)` less `ln(usual distance)`. Call them *d1*, *d7* and *d28*. Then

    z = 0.40 - 1.42 (on a Saturday or Sunday) + 0.49 d1 + 1.89 d7 + 0.69 d28
    chance = 1 / (1 + exp(-z))

| If all three lengths were | Monday to Friday | Saturday or Sunday |
|---|---|---|
| 30% above usual | 77% | 45% |
| As usual | 60% | 27% |
| 30% below usual | 40% | 14% |

The five numbers come from `statsmodels.api.Logit` on the 3,058 days from 2018-08-16 to
2026-12-29. **They never change.**

**Its rival is the first rule.** The score is the same, the squared distance between the
chance and what happened, on the same days, from 2027-01-04.

**When it is judged.** Once, after 1,092 days, so after 2029-12-30, the date that already
decides for 14.6. The average gain over the first rule in each period of 28 days is tested
with `scipy.stats.ttest_1samp`, one-sided at 5%:

| If it is better by more than luck | If not |
|---|---|
| **A finer look at the price says more** | Not shown to say more |

**How likely is it to pass, if the coming days are like the past?** Learned on the days
before 2021-08-17 and scored on those after, its error was 6.9% smaller than that of the
first rule, and it was right on 69% of the days against 65%. In periods drawn again at
random it would pass 85% of the time after three years, 68% after two and 38% after one.
Learned on the days before the four other dates of the table above, the gain was between
4.3% and 8.5%, and three years were enough between 70% and 98% of the time.

**What was tried before choosing.** Four forms with the price alone: the last 14 days only;
1, 7 and 28 days, with weekends apart; the same with every weekday apart; and that with
which way the price went. The last three were nearly equal, so the simplest of them is
proposed.

**What stays as it is.** The first rule, its file and its two dates. This one is a dataset
of its own, written by `datagen` on the same run, with the same promise: a chance that is
written is never written again. To be scored from 2027-01-04 it has to be on `main` before
that day begins. If it is later, the first Monday after counts, and the date that decides
moves with it.

**What it is not.** It does not say up or down, and it is not a way to earn money.

## Phase 15 — The hidden force

Chosen by the maintainer on 2026-12-31 from the ideas in "Where to go next", where
the thinking behind it is. The other ideas there follow one by one.

| # | Step | Status | Notes |
|---|---|---|---|
| 15.1 | Article: is there a hidden force behind Bitcoin's price and chain, and how many are there? | DONE 2026-12-31 | `is-there-a-hidden-force-behind-bitcoin`. The rules were accepted by the maintainer on 2026-12-31. **Measured 2026-12-31: separate forces, and at least one.** The one confirmed is felt by how far the price travels and how much is traded, and by nothing on the chain in both parts of the days. The chain has one of its own in each part, but not the same one. The text was reviewed cold on 2026-12-31 and corrected, and accepted by the maintainer. The reviewer's main point: the rules can miss a weak force that both share, and this was close |
| 15.2 | Article: does a storm in the market start suddenly? How it starts, how it fades and how long it lasts | DONE 2026-12-31 | `does-a-storm-in-the-market-start-suddenly`. Chosen by the maintainer on 2026-12-31. The rules were accepted by the maintainer on 2026-12-31. **Measured 2026-12-31: undecided, and very close.** Over 93 storms the week after the peak was 9.6 points stronger than the week before, and the limit was 10. A difference is there, more than luck gives, but it is not shown to be large enough. The text was reviewed cold on 2026-12-31 and corrected, and accepted by the maintainer. The reviewer's main point: in more than half of the storms the day before the peak is already strong, so "sudden" is not shown |
| 15.3 | The first conjecture: storms fade more slowly than they grow | WIP | Accepted on 2026-12-31, below. Judged once, on the first 40 storms with a peak on 2027-01-14 or later. Counted each January |
| 15.4 | Article: what changed on the chain around 2023? | IDEA | Opened by 15.1, where the chain's own force was not the same before and after |
| 15.5 | Article: when did Bitcoin behave strangely? The strange moments of the market and the chain, from our data alone | DONE 2027-01-02 | `when-did-bitcoin-behave-strangely`. The maintainer proposed on 2026-12-31 to find the strange moments first and to look for outside influences only afterwards. The rules were accepted by the maintainer on 2026-12-31. **Measured 2026-12-31: apart.** Of the 25 strangest moments of the market, 1 falls within 3 days of one of the chain, and luck alone gives 1 or 2. The list has 45 ordinary days beside them. The text was reviewed cold on 2026-12-31 and corrected, and accepted by the maintainer. The reviewer's main point: the market's list depends on how the price distance is measured, and only 5 of its 25 days stay on another scale. The answer does not depend on it |
| 15.6 | Article: did the news come before the strange days? The first search for outside causes | DONE 2027-01-02 | `did-the-news-come-before-the-strange-days`. On the list of 15.5, with its ordinary days. A script counts the economic news on Wikipedia's page of each day, so nobody who knows the list judges anything. The rules were accepted by the maintainer on 2027-01-02. **Measured 2027-01-02: no sign of it.** In 45 pairs there were 1.8 entries before a strange day and 1.6 before an ordinary one, and luck easily gives that. The rules often miss a small difference. The text was reviewed cold on 2027-01-02 and corrected, and accepted by the maintainer. The reviewer's main point: only 6 of the 152 entries name bitcoin or another cryptocurrency, so this says little about news of Bitcoin itself |
| 15.7 | Article: are days with a US interest rate decision different? | IDEA | The dates are known in advance, so the day itself may be counted. Left out of 15.6 |

### The first conjecture, 15.3

**Proposed and accepted by the maintainer on 2026-12-31.** The statement and its rules do not
change from here on.

> **Storms in the Bitcoin market fade more slowly than they grow:** the week after the
> strongest day of a storm is usually wilder than the week before it.

**Where it comes from.** `does-a-storm-in-the-market-start-suddenly` found it on 93 storms,
from 2017-09-28 to 2026-11-18. The week after was the stronger one in 67% of them, and by
9.6 points in the middle storm. The article had asked for 10 points, so its answer is
"undecided". This statement is weaker on purpose: it says that there is a difference, and
not how large it is.

**What was tried on the way.** One question with one set of rules, and five other choices
beside it. All five pointed the same way. It was not picked out of many patterns.

**What counts as a storm** is what the article says, with its own numbers: the measures, the
13 weeks around each day, a peak of 90 or more that is the strongest of 21 days, and the
seven days on each side. One thing is made fixed. The article ranked each day among all its
days. A new day is ranked among **the same 3,339 days of the article**, and not among the new
ones (`scipy.stats.percentileofscore`, `kind="mean"`, against the values at commit
`711116fafa3245283f158f8d7e9fd956a96042e5`). So the scale never moves.

**Which storms count.** Those with a peak on 2027-01-14 or later. The ten days before such a
peak begin on 2027-01-04, and the article did not see any of them. Each storm is known only
six weeks after its peak.

**When it is judged.** Once, on the first 40 storms. There were 11 a year up to 2022 and 9 a
year since, so that is in four or five years. For each storm the figure is the average
strength of the week after, less that of the week before:

| Read from the top | The conjecture |
|---|---|
| The median is above zero, and `scipy.stats.wilcoxon`, one-sided, gives less than 0.05 | **Held.** It is still not proven for all time |
| The median is zero or less | **Broken** |
| Anything else | **Not shown** |

**Why 40.** Storms were drawn at random from the 93, 4,000 times for each number:

| New storms | Held, if they are like the old ones | Held, if the difference is half as large | Held, if there is none |
|---|---|---|---|
| 20 | 53% | 18% | 5% |
| 30 | 70% | 25% | 5% |
| 40 | 82% | 30% | 5% |
| 60 | 93% | 40% | 5% |

If there is no difference, it is broken about half of the time, and "not shown" in most of
the rest. So a weak difference will probably end as "not shown", and that has to be said when
it happens. Sixty storms would be surer, and would take about two years more.

**What is built now: nothing.** The chance of a day has to be written down before the day, and
that is why the two fixed rules need datasets. This statement is the same for every storm, and
the price is published anyway. The date of the commit that accepts it is the proof that it came
first. Once a year, in January, the storms so far are counted and noted here. That count
decides nothing. The judging is an article.

**What would stop it.** If the price data ends or changes its source before the 40th storm, it is
"not shown".

**What it is not.** It does not say when a storm comes, whether the price will rise or fall, or
that storms start suddenly.

## Bugs

Found on the live site, not yet fixed. A row leaves here when the fix and a
test that fails without it are both in.

Nothing open. An outside review of the dashboard on 2026-12-23 raised six
things; three were bugs and all three were fixed the same day -- the price
axis losing the first character of every label, the wheel zooming a chart
rather than scrolling the page, and the dashboard never saying where the price
comes from. Two of the six did not survive checking and are in Decisions below
rather than here, because a review copied into a backlog unchecked turns into
a list of chores nobody can tell apart from the real ones; the sixth and the
rest are in Later. The earlier price chart tooltip freeze, reported
2026-12-21, left on 2026-12-22. What each was and what it cost is in Decisions
below.

## Later / ideas (not planned yet)

| Idea | Status | Notes |
|---|---|---|
| Addresses from `pub_key` (type + hash, not text) | MOVED 2026-12-25 to Phase 12 | Derived when read, by `datagen.addresses`, rather than stored. Balances also need inputs, which 12.4 brings |
| Spent outputs from `rev*.dat`: fees, coin age, volume without change | MOVED 2026-12-25 to Phase 12 | The coins are stored there; the datasets made from them are not planned yet. Avoids the huge inputs-to-outputs join |
| crawl detects a block file cut mid-block (check `fread`) | MOVED 2026-12-25 to 12.1 | Known limitation, documented in `testkit/` |
| crawl writes SQLite directly (binary, no SQL text) | PARKED | Most of the load time. 12.3 measures the loading, so it decides whether this is worth taking up |
| Romanian translation of articles | PARKED | |
| The candlestick similarity search on the dashboard, computed in the browser | MOVED 2026-12-17 to Phase 8 | Parked on 2026-12-16 for the reason Phase 6 is parked, articles first, and unparked once the article about the tool was written. What was measured before parking, and the two conditions set then, are in Phase 8 |
| Reaching a draft from the site: the index carries every article with its status, and `articles.html?drafts=1` shows the unpublished ones | IDEA | Considered on 2026-12-16 and deliberately not done. A static host cannot list a directory, so the index is the only place the site learns an article exists, and it holds the published ones by design -- which leaves a draft reachable only at `article.html?a=<slug>`. That is accepted for now: the cost is two bookmarks. Reconsider if the Phase 7 drafts make it tedious |
| The width of a figure in an article | IDEA | It sits in the 66ch reading column, so the eight-band legend scrolls rather than fitting. Good enough for now (2026-12-15); the alternative the design rules allow is breaking out to the page width, which needs a width that does not use `vw` if it is not to add a scrollbar |
| Article: the transactions got small — the 0-0.001 BTC band went from 2.5% of transactions on 2017-08-17 to 59.7% on 2026-12-12, while the price went from $4,285 to $47,625 | IDEA | Found while writing the 1.4 spike. A share moves because its numerator or its denominator moved, and saying which needs the amounts series beside the bands |
| Price source: ask Binance in writing about republishing the daily BTCUSDT klines, or move to an explicitly licensed source | PARKED | Opened by 10.10, which closed by deciding not to need the answer. Worth doing only if the series ever has to be licensed rather than labelled |
| An MCP server or an API over the datasets | PARKED | Only if 10.7 shows that agents actually arrive. A static host cannot run one; a package that reads the files from GitHub could run on the agent's own side |
| The similarity panel says "weeks" over a five-day window | IDEA 2026-12-23 | The heading asks "Which earlier weeks looked like this one?" while the control beside it says Days and the default is 5, and the subtitle says "5-day windows" in the same breath. Raised by the 2026-12-23 review. Wording, in the one panel whose point is that a similarity is relative to the question asked |
| Distance is explained below the table that uses it | IDEA 2026-12-23 | The note that makes 4.15 and 0.585 readable sits after the table a reader meets first, so the numbers are met before the sentence that gives them a scale. Same review, same panel as the row above, and probably the same commit |
| "528 points" in the bands subtitle | IDEA 2026-12-23 | True and terse, as the 2026-12-23 review said. It is how many points remain after bucketing to the window, which the subtitle never says and a reader has no way to guess. Either say what they are or drop them |
| The dashboard has no loading state | IDEA 2026-12-23 | The panels hold their em-dash placeholders while about 1.75 MB of JSON arrives, which reads as broken rather than as busy. Raised 2026-12-23. Worth care rather than a spinner: the page's first claim is that nothing is precomputed, and a reader watching it compute is seeing that claim kept |
| 24h and 7d change on the three cards | IDEA 2026-12-23 | Asked for by the 2026-12-23 review. A card states what the day is and not what it did. Not free: the yellow slab rule allows one bold figure per screen, so a change would be a second figure on the card that already carries the loudest one |
| Mini-charts of the matched windows in the similarity table | IDEA 2026-12-23 | The strongest of the 2026-12-23 review's suggestions, and the one it thought would bring people back: ten rows of dates and two decimals, where the thing being matched is a shape nobody is shown. Each row already links to its window on the dashboard, so the shape exists; what is missing is seeing the ten together |
| A report on one finished day: what was special about it, and what was ordinary | PARKED 2026-12-27 | Waits for two things: the article in the row below, and datasets made from the spent coins, because price, transaction count and amounts alone would make the reports repeat themselves. Where it would live is open: a page of the viewer, a separate app, or videos. Learned from a trial that was not kept: only a finished day can be compared, so it is about yesterday at the latest; amounts must be compared with the same weekday, because weekends are regularly quieter; it must be able to say "an ordinary day"; and the data says what happened, never why |
| Article: what makes a day special, and why most days are not | IDEA 2026-12-27 | Comes before the report above, which needs its definition. The trap is counting: with a dozen measures, most days are extreme in at least one of them by chance, so "special" has to be defined before looking and its base rate stated |

### Where to go next: open ideas, 2026-12-30

A brainstorm, written down so that it is not lost. **The hidden force
was chosen on 2026-12-31 and is Phase 15; nothing else here is planned yet.** An idea that is chosen becomes a phase, with its rules written
before its days are looked at.

The aim they share: the data is public, and so is what was tried with it. Nobody,
person or AI agent, should have to compute the datasets again or walk a road
that is already known to be closed.

| Idea | In one line | Needs |
|---|---|---|
| The hidden force | Describe what pushes the price and the chain from its effects, without naming it | The datasets we have |
| Outside influence | If something outside the chain moves the price, what traces would it leave? | A list of dates first; hourly and other markets' prices later |
| Conjectures | Exact statements that seem true and are not proven, with a public score | The datasets we have |
| The map of paths | One short list of everything tried, including what failed | Nothing new |
| A local assistant | A program people and AI agents run themselves, which answers questions from the data | A first version without AI |

They could join: the forces suggest conjectures, new days judge them, and the
map remembers which ones broke.

#### The hidden force

Objects fall and nothing is seen to pull them, so there is a force, and it can be
described before it is understood. The first question is how the price would move
if nothing pulled it. The usual answer is random steps; what does not fit that is
the trace of the force.

What our articles suggest so far, to be tested and not assumed: no sign of
tomorrow's direction, a strength with memory (wild days follow wild days), weaker
at weekends, and felt by the price and the chain on the same day.

Whether it is one force or several is to be measured:

1. Take away what is known: the slow growth and the weekly rhythm.
2. Count the hidden causes behind how the daily measures move together, with
   factor analysis from a pinned library, and count them on shuffled days too.
3. See which measures feel each one.
4. Describe each one: when it was strong, how long it lasts, how it fades.
5. Look for the same ones in years kept closed until then.

- **Trap: arithmetic.** Some measures are tied by how they are made, as more
  transactions usually mean more coins created. That would look like a force.
- **Trap: a force can always be invented that fits the past.** It means something
  only if it tells us something we have not looked at yet.
- Finding no more than shuffled days give is an answer too.

Possible first article: "Is there a hidden force behind Bitcoin's price and
chain, and how many are there?"

#### Outside influence

Our articles did not show that the price is detached from the chain. They showed
that, day by day and with the measures we have, the chain says little about the
next day. An outside influence is plausible and not demonstrated. "Outside" can
also mean two places: the wider economy, or the crypto market itself (futures,
forced sales).

| Trace | What we think of it |
|---|---|
| Trading volume knows something about tomorrow | Weak. The hint in 14.4 did not hold for the question of 14.7, and volume is the market itself |
| The price moves with stocks, the dollar or gold | Needs new data, and licences checked first. Shows a link, not who moves whom |
| The clock: large moves gather at certain hours | The strongest. Needs hourly prices |
| The chain reacts and does not lead | Fits what we saw, but would look the same if the cause were inside the crypto market |
| Quieter weekends | Already measured, and does not separate them: both the price and the chain are quieter |

- **The order, decided by the maintainer on 2026-12-31:** first find when our own data
  behave strangely, then search for causes. It avoids choosing news because it seems
  to fit. Steps 15.5 and 15.6.
- **A small step for later:** does the price travel further on days when the US
  central bank announces its interest rate? The dates are public and set in
  advance, so nobody can pick them afterwards. There are about eight a year,
  around 75 since 2017: enough to see a large effect and not a small one.
- **Explore on the older years only**, and keep the recent ones closed until the
  rules are written. Otherwise the test confirms what was already seen.
- **Causes are collected apart from the description.** A diary of events is
  written without looking at the price, and compared with the force only once
  the force is described.

#### Conjectures

A conjecture is worth keeping only if it can still lose. Each one says exactly
what happens and when, how it was found and how many others were tried with it,
and what would break it. Only days after it was written count.

| Kind | Example | Judged |
|---|---|---|
| Calendar | On the third Sunday of September the price falls | Once a year |
| When this, then that | After three very calm weeks, a wild day comes within ten days | Many times a year |
| Always true | The price never travels less than a certain distance in a whole month | One day can break it |

The last two are preferred: they are judged sooner, and they say something about
how bitcoin behaves rather than about the calendar. The examples are only
examples.

**Finding patterns is easy; telling one from luck is not.** A quick count on
2026-12-30, not an article: 336 rules of the form "the Nth weekday of a month",
each with 9 or 10 days between August 2017 and 2026-12-29. In two of them the
price went the same way every year: the third Sunday of September, down 10 times
of 10, and the third Sunday of January, down 9 of 9. In neither did the number of
transactions always go one way too. On shuffled days there was about one such
rule on average, and two or more in 30% of 2,000 shuffles. So two is what luck
gives.

The first one is accepted, in Phase 15, step 15.3. It is of the second kind.

#### The map of paths

One short public list, where each entry says what was tried, on which days, what
came out and what is still open. An agent can already find our data, questions
and answers; what was tried and dropped is only deep in this file. It also keeps
us honest: the more ideas are tried on the same days, the more likely one looks
good by luck, and the map keeps the count.

#### A local assistant

Added 2026-12-31. A program that anyone can run on their own computer, and that
answers questions from the published data: "how many bitcoin moved last Sunday,
and is that a lot?"

- **The program calculates and the language model only talks.** A small model
  invents figures easily. So the figures come from ordinary, tested functions
  that read the datasets, and every answer names the file, the days and the
  version it came from.
- **It has two parts.** The functions are useful to an AI agent by themselves,
  because the agent already has a model. People need a model on top.
- **It must be able to say "the data cannot answer this"**, above all to
  questions about tomorrow's price, and to say what was already tried.
- **The first step has no AI:** collect about twenty real questions, and see
  which of them a handful of functions can answer.

It is the same thought as the parked "MCP server or an API" above. That one waits
for agents to arrive; whether this should wait for the same reason is open. The
code would live in a repository of its own.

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
| 2026-12-17 | An article that measures nothing may be published without an analysis or results. The publishing shape was written for an article that answers a question with data; an article explaining how the site works answers none, and a `QUESTION.md` for it would presuppose the analysis it does not have. The exemption is narrowed by the prose rather than by the subject -- one measured figure means an analysis produced it -- because the risk it opens is an explanation that quotes a number it never computed. |
| 2026-12-17 | Before launch the repository is not a public record: a draft or an unread page is removed or rewritten outright, with no correction note. The freezing rule exists so that a reader's record is never silently altered, so its force comes from being rare and from attaching to work somebody actually read. Dressing a pre-launch change of direction as an erratum states an event that did not happen -- nothing was corrected, a stale draft was carried along by a folder move -- and spends the mechanism before there is anything to spend it on, so the next note, on a figure that really was wrong, reads as boilerplate. The discipline attaches at launch, not at commit; `how-to-check-a-number` was rewritten under this, and the pilot stands as it is |
| 2026-12-19 | The data is the product, and it has two audiences: people and AI agents. BTC_pulse aims to be where an agent goes for Bitcoin data it can find, understand, trust and use -- free, no account, plain files at stable URLs, pinned to commits, verified against our own node, every derived figure reproducible. People are not demoted by this: the articles and the dashboard are how the project is found, and a reader checking a figure is how a wrong answer is caught. |
| 2026-12-19 | Phase 10 is closed. Thirteen rows: eleven done, one decided against, none abandoned. What it changed is measurable and was measured twice against the same four sealed questions: in the baseline every agent reached a definition by reading `datagen/src/*.py` and one spent three hops through `dashboard.js` and `data.js` to learn a dataset URL; in the rerun none opened a Python file and five of six opened no JavaScript. The answers were right both times, so what the phase bought is not correctness but that the published files are now sufficient on their own. Two things it could not settle: whether a search engine will ever carry anyone here, which needs time and another spike, and whether an agent that has genuinely never heard of this project can do the same, which needs a harness this machine cannot build. Both are written down rather than assumed. |
| 2026-12-19 | Code under MIT; our on-chain data, article text and results under CC0 1.0, as loose as possible, with citation requested rather than required. The price series stays Binance's: republished unaltered from the public API, labelled with its source, and no license is granted on it by BTC_pulse. No free price source with a legitimately granted permissive license was found; the explicitly licensed ones (Coin Metrics CC BY-NC, Binance Vision CC BY-NC-SA) are non-commercial, and CC0 copies on Kaggle cannot grant rights their uploaders never held. This replaces a CC BY 4.0 row written earlier the same day, under the pre-launch rule of 2026-12-17: it was never read by anybody, so it is rewritten rather than corrected. |
| 2026-12-20 | `how-to-check-a-number` is rewritten rather than corrected. Pinning an article's charts to the commit it names made three of its sentences false: the chart was described as drawn from the datasets "as they stand while you read" and as something that "will look different next month", and the citations were described as looked up when the page loads, which the generator now does offline. None of that is a figure being wrong, so an erratum would state an event that did not happen -- the pre-launch decision of 2026-12-17 covers exactly this, and this is the second time it has covered this article. The slug is kept, so `llms.txt` and the one existing link still resolve and no address dies. The replacement drops the two-kinds-of-chart section for one kind: every chart in an article is frozen, because an article is a claim about a day, and the dashboard is where data that moves lives. It gains a section on reading the page without running anything, which is a property this phase created and which a test now holds. |
| 2026-12-21 | An article says who wrote it and who accepted it, in two free-text headers: `written:` and `reviewed:`. Until now the disclosure existed only in the git trailers, where a reader of the site would never look. `reviewed:` means read and accepted for publication by the party named, and nothing stronger -- not that the statistics were re-derived -- and `AGENTS.md` says so, because a word like that drifts upward if left undefined. The values are free text rather than a controlled vocabulary: "ai-written" will not say what wrote it in a year, and "human" is a true answer somebody will want. A published article carries both and a test refuses one that does not, so the disclosure cannot quietly lapse; a draft carries only `written:`, because nobody has accepted it. Done before launch deliberately -- an article freezes at publication, so a header it does not carry then is one it can never carry, and all six existing articles were stamped while that was still free. The two fields are also `author` and `reviewedBy` when 11.7 writes schema.org. |
| 2026-12-22 | The price chart's tooltip froze the chart, and the fixtures are why no test said so. Reported from the live dashboard on 2026-12-21: the pointer reaching today stopped the price chart responding while the others carried on, `point.data is not iterable` once per mouse move. Reproduced in a browser against the vendored ECharts before anything was changed, which settled two things the file alone could not. ECharts hands a formatter both the item the series was given and the numbers it was given as, and for a plain point they are the same array -- so `data` worked for every day but the one the running day wraps to draw it dashed, where `data` is the wrapper and `value` is still the numbers. And the freeze is real rather than inferred: after the throw the tooltip keeps the content of the last day it drew and stops following the pointer, measured against the same chart with no running day, which updates every time. The fix is one word, `point.value`, which holds however a point comes to be wrapped later. The lesson is in the tests, not the fix: two files handed the formatter a point carrying `data` alone, a shape ECharts never sends, and both went on passing while the live chart froze. A fixture that invents the library's shape tests the test. Both now carry what ECharts carries, one of them through a helper so the next fixture cannot be half a point, and the wrapped day has a test that fails without the fix with the reported error. `charts.js` reads the item the same way but asks whether it is an array first, so a wrapped point there would print a thin line rather than freeze; nothing wraps one, and that wrap is still the only per-point style in the viewer. |
| 2026-12-22 | An article's address is the folder that holds its working, `articles/<slug>/`, and `article.html?a=<slug>` is a second address kept alive rather than the canonical one. Both serve the same article and a reader with a browser cannot tell them apart, which is why the choice looked like taste until it was fetched: with no scripts run the folder gives 2,532 words of the pilot and the shell gives 20. `llms.txt` is written for readers that run nothing, so naming the shell there was publishing an empty page to exactly the audience the file exists for. The old route stays because addresses that have been published do not get to die, and because presentation mode is behind its query; nothing of ours points at it now. Deliberately not done here: a `rel="canonical"` on the shell pointing at the folder, which is the right fix for two addresses holding one article but is the first canonical link on the site -- it belongs with the sitemap and the schema.org rows, where every page gets one. |
| 2026-12-22 | The catalogue page is written by `datagen`, in Python, and that is the second answer to "who renders a document" rather than a contradiction of the first. An article's page is generated by the viewer's own modules because an article is the viewer's work shown without a browser. The catalogue is not: it is a description of the data, written beside the data, by the thing that writes the data -- which is also the only thing that knows the description has moved, and it moves hourly. The rule that matters is one renderer per document, so `catalog-page.js` is deleted rather than kept: a page written offline and drawn in the browser as well is exactly the drift being avoided. `GUIDELINES.md` said documents are generated by the modules that would have drawn them, which was true when articles were the only document; it now says the rule and what decides which renderer. The page stays at `viewer/catalog.html` rather than moving into `datasets/` where the sync already publishes: the address is named by five navs, `llms.txt` and the retired site's redirects, and a published address is worth more than a line of shell. |
| 2026-12-22 | A `rel="canonical"` names a page and never a fragment. Found while briefing 11.1a, which had been planned the other way: Google's canonicalization documentation gained a "don't specify a URL fragment as canonical" line in September 2024, and a fragment there is at best ignored. So where a page both points at a section and declares its canonical address, the section goes in the link a reader follows and the canonical stays bare. This is the rule the discovery rows inherit: when 11.6 and 11.7 give every page a canonical, an article reached at `article.html?a=<slug>` names `articles/<slug>/` and nothing after it. |
| 2026-12-22 | A generated file that a test holds to its sources may only state facts older than the commit it lands in. Found on `lastmod`, which 11.6 had planned as "from git or the data and never typed": neither survives a test that regenerates the file. The generator runs before the commit it is part of, so for a file that same commit changes it can record only the *previous* commit's date -- and once the commit lands, regenerating gives a different one, so every change to a listed page would need a second commit to settle. A date read from the data is worse for the catalogue page, which the hourly sync rewrites. So the only date stated is a published article's own day: written down already in `articles/index.json`, checked by a test, a fact about the article rather than about the last time somebody ran something, and unmoved by regenerating the markup. Everything else says nothing, which an engine reads as unknown -- where a date that is nearly right teaches it to ignore the ones that are right. 11.7 inherits this: a `dateModified` in schema.org is the same question asked again. |
| 2026-12-22 | A release is named by the day it was taken, and the DOI this project states is the one that covers all of them. The first tag in the repository's history had to choose a scheme, and semantic versioning would promise a stable interface this project does not offer while saying nothing about the only thing a citation needs, which is how much data is in it -- `v1.0.0` does not tell a reader whether their figure is in there. `v2026.12.22` does, and it is what the README already said a release is: a dated snapshot of a repository whose data grows daily. Zenodo then mints two DOIs, and the difference is not cosmetic: one resolves to the newest release forever, one names a single release and never moves. `CITATION.cff` and the catalogue state the first, by the argument that keeps a commit out of the citation file -- a version typed into a committed file is stale at the next release, and this one is never stale. The README names both, because a reader citing the release itself needs the second and is the only one who does. |
| 2026-12-22 | An article's `author` in schema.org is plain text, and not a `Person`. The two header lines of 2026-12-21 are free text on purpose, because a fixed vocabulary for what made an article would have to be guessed at now and be wrong later -- and schema.org forces exactly the guess that decision refused: `author` expects a Person or an Organization, and "Claude Opus 5" is neither. Writing it as a Person would state, in the form a machine acts on without reading the page, that a person of that name exists. The expected type is a soft constraint rather than a rule, and text in that position is read as a name, so the disclosure survives into the markup and no claim is made that the header does not make. What it costs is Article rich results, which these pages are not eligible for anyway, carrying no image. `reviewed:` needs none of this: it names a person, and `reviewedBy` takes one. Decided with the alternatives written out, because it is a public statement about who wrote the articles rather than a detail of the markup. |
| 2026-12-19 | Pages that carry content are also served as plain HTML needing no JavaScript, generated offline and committed. A crawler that does not run scripts sees an article page as 115 characters, so the page does not exist for it, and most AI crawlers are such readers. This is not a build step: nothing is built at deploy time and the site is still served exactly as the repository holds it. It follows the 2026-12-16 rule rather than bending it -- offline code writes files, the browser reads files and draws them -- but it does add a second exception to "published raw data, or nothing", which `GUIDELINES.md` gains in the same commit as the generator rather than leaving implied. What makes it safe is the same thing that makes an article's results safe: one writer, one reader, and a test that fails the moment the committed output stops matching its sources. |
| 2026-12-20 | Pull requests from `dev` to `main` are merged as merge commits, never squashed. A squash rewrites the branch's commits into a new one with a new identity, so `dev` stops being an ancestor of `main`; every later catch-up merge then replays changes that are already present, as conflicts, and deleting and recreating `dev` becomes the only cure -- which is why many projects believe that ceremony is required. With merge commits it is not: after a pull request lands, `git merge --ff-only origin/main` makes `dev` level again, and during ordinary work, when the hourly sync has moved `main` ahead, a plain `git merge origin/main` keeps `dev`'s own commits. `dev` is never deleted. |
| 2026-12-20 | A document is a file; a tool is a program. The rule that derived data is never committed is about data, and it had been applied to pages as well -- which is what made the articles invisible to anything that does not run JavaScript, and what put three of 11.3's four open questions on the board. A stale number misleads a reader; a stale sentence only needs writing again. So an article and the catalogue are documents: generated offline, committed, held to their sources by a test. The dashboard and the explorer are tools: live, interactive, nothing committed. A page may be both, and then the markup carries the whole claim while a script only enriches it -- a number that appears solely on hover is not published. Written into `GUIDELINES.md` rather than left as a phase decision, because it decides cases this phase will not meet. |
| 2026-12-20 | An article's page is `articles/<slug>/index.html`, and it is the article rather than a copy of it. The folder already holds the analysis, the results, the question note and the pinned requirements, so the address that holds an article's working becomes the address of the article. One artefact means the canonical URL, which data each version reads, and how to stop two renderings drifting are not decisions to take -- they are questions that stop existing. `article.html?a=<slug>` keeps working, because `llms.txt` names it and reader URLs are not broken for tidiness. |
| 2026-12-20 | A figure inside an article does not navigate, and this is now a rule rather than a practice. `article-charts.js` has passed `zoom: false` all along, for a usability reason -- a wheel the page does not scroll with. The stronger reason is that the caption asserts a span, so a reader who can pan or zoom is no longer looking at the figure the sentence above it describes, and an article is a frozen claim. It also makes the markup version complete rather than degraded: what a scripted reader gains is tooltips and hover, never different data. Exploration is offered by the link to the dashboard, which is the tool. If the data will not fit one view, the answer is aggregating, splitting or a different encoding -- never a scrollbar. |
| 2026-12-20 | Presentation mode is kept. It was considered for removal as a source of complexity, and the spike found it is not one: it survives the move to generated articles with no change at all, because `deriveBeats` is pure and `mountStage` already takes its beats as an argument. It serves a stated goal -- videos, beside articles, in "Where we are going" -- and carries 24 tests. The one fault the spike turned up belongs to the viewer, not the stage: `echartsReady` resolves its source against the document, which breaks at any depth but `viewer/`. |
| 2026-12-23 | An outside review of the dashboard is checked claim by claim before any of it is acted on, and two of this one's six findings were rejected. **The bands chart has a tooltip.** The review reported none and read the colours as indistinguishable without one; `bandsChart` sets an axis-triggered tooltip with its own `bandsTooltip` formatter, and the ramp is a sequential one because the eight bands are ordered, which is the right encoding for them rather than an accident. The reviewer worked from screenshots and never hovered, which is a thing to expect of that kind of review rather than a complaint about it. **The price panel standing half empty over "All" is the shared x range, not a fault.** Every time-series chart on a page holds one range and zooms with the others, which is what lets the three panels be read against each other; the price series starting in 2017 against chain data from 2009 is what that costs on the widest period. Letting one panel pick its own range would buy a fuller chart by breaking the comparison the page exists for, so it stays, and this line is here so that nobody reading the review later fixes it. The review's figures were stale as well -- 14 of 3,441 windows and a top match in October 2023, against 40 of 3,400 and April 2019 on the day it was checked -- so its observations were worth having and its numbers were not worth quoting. What did survive is the three rows now in Bugs and six in Later. |
| 2026-12-23 | A unit belongs in a chart's subtitle and in its tooltip, and never on an axis label. Found as a bug rather than reasoned out: the price axis was formatting labels with `unit`, which appended " USDT" to each, and `plots.js` draws into a fixed `grid.left` of 64 with no `containLabel`, so a label too wide was cut from the left rather than given room. The live axis read "6.4k USDT" and "39.7k USDT" -- the tails of "66.4k" and "39.7k" -- beside a card reading 47,078 USDT, on the one chart a reader checks the headline figure against. The fix was to take the unit off the axis rather than to widen the grid, because widening treats the symptom and the design rules already put a unit in the subtitle, which this chart's subtitle carries. Every other axis in the viewer was already formatting with a bare `compact` or `format`, so the rule is what the code did everywhere but here; it is written down now because the exception looked deliberate and read as deliberate for as long as nobody compared the axis with the card above it. The explorer was never affected, `charts.js` setting `containLabel: true` -- which is the other way to be safe and is not the way `plots.js` works. Two tests: the price axis says the number while the tooltip says the unit, and the sibling line chart takes its format and never its unit, that one taking both as separate arguments and so being wireable into the same mistake. |
| 2026-12-23 | The wheel scrolls the page and `ctrl` and the wheel zooms a chart, on the dashboard and in the explorer alike. ECharts' `inside` zoom takes an unmodified wheel and calls preventDefault when it does, so a reader scrolling toward the next of four stacked panels re-periodded the one under the pointer and the page stayed where it was, with nothing saying so. **Naming a key fixes both halves**, and that was checked against the bytes this repository ships rather than against the documentation: in 5.4.4 the wheel handler computes whether zoom or move is available before doing anything, `preventDefault` lives inside the dispatch helper that only an available behaviour reaches, and the availability test returns `event.ctrlKey` when the option is the string `ctrl`. So an unmodified wheel is not touched at all. **`ctrl` over `shift`**, which was the alternative: ctrl is the convention a reader arrives with from maps and from every other charting library, and it can be named in four words beside the period buttons. The cost is the browser's own ctrl-and-wheel page zoom while the pointer is over a chart -- the keyboard and the browser menu still zoom the page, so nothing is taken away, but it is the one real argument for `shift` and it is a one-word change if it is ever wanted. **The explorer was fixed in the same breath although nobody reported it**, because it had the same `inside` zoom on default settings; it has a slider as well so the wheel was never the only way to zoom there, but a reader scrolling past a chart does not know which page of the site they are on, and two answers to the wheel would be worse than either. Zoom is not simply removed, as it is for a figure in an article under the decision of 2026-12-20: wheel zoom here writes the window into the URL, so it is how a reader picks an arbitrary period and gets a link to it. The option is built in one place for the three dashboard charts, which `echarts.connect` joins and which would otherwise have three chances to disagree about it. Five probes; two of them bit nothing first time and found two real gaps in the tests rather than in the code -- the `zoom: false` case was asserted for one builder of three, and each builder's `filterMode`, which the key must not disturb, was held nowhere. |
| 2026-12-23 | The dashboard names Binance on the panel that draws its price. The catalogue had said it all along, `llms.txt` had said it and the licence note had said it; the page where almost every reader meets the number had not, and the catalogue is the page almost nobody opens. It matters more for this series than it would for the other two, because the project's position is that the price is Binance's, that nothing is licensed over it and that use is subject to their terms -- a reader who never meets that sentence cannot act on it. The subtitle names the source and says the terms are not this project's; the full sentence stays in the catalogue, which the header links to. The test is tied to the catalogue's own `license` being `NOASSERTION` rather than to the word "Binance", so the obligation follows the fact: a series this project did license would not need the sentence, and one that stopped being republished would stop needing it without anybody remembering to delete a test. |
| 2026-12-23 | A card says how long ago the datasets were written, and the time it says is read from the catalogue rather than from an HTTP header. The cards used to carry "close so far on 23 December 2026, a day still running" -- the longest line on the page, three times over, saying what the footer already says and the shading already shows. They now carry `synced 19m ago`, with the exact minute as the title for whoever is checking rather than glancing, and the footer keeps the minute and drops the relative phrase, so the page states each of the two once instead of the pair of them four times. **What the change turned up is the part worth recording.** The write time had been read from the `last-modified` header of the datasets, and that header is not what it looks like: GitHub Pages stamps every file it serves with the time the site was deployed. Measured, not assumed -- `sitemap.xml` and `viewer/index.html`, neither changed for days, carried the same second as the datasets. So a commit touching one line of CSS made week-old data look minutes old, and the one thing the figure exists for, telling a live sync from a dead one, could not work. `datagen` now writes `generated` into the catalogue in the same pass that writes the datasets, which is the only thing that knows; the clock is a parameter so the catalogue is the same bytes built twice, and it is normalised to UTC so a sync on a machine set to local time does not publish an hour that means nothing. The header is still read and still reported as what it honestly is -- when the host last served a new copy -- and is no longer used for this. The catalogue is fetched only by a page that says something about it: an article draws a chart of the datasets and says nothing about when they were written, and eighteen kilobytes it never reads is eighteen kilobytes. **What this cost, and the maintainer chose it knowing:** the cards no longer say the figure is a part-day. The shading on the charts and the footer's "is under way and is drawn shaded" still say so; the cards do not, and a reader who looks only at them will read a running total as a finished one. Offered with the warning kept and the warning moved, and `synced 19m ago` alone was the answer. |
| 2026-12-24 | `dev` catches up with `main` by merging, never by rebasing or pulling with `pull.rebase`. The rule was already in `AGENTS.md`; what was missing was the cost, so here it is. `pull.rebase = true` sat in `.git/config` and two `git pull`s on `dev` rewrote it: each dropped the merge commit that had just taken `main` in, and the second replayed **seventeen hourly sync commits** as new ones. `git cherry` marked all seventeen upstream-equivalent -- the same patches, different hashes -- so `dev` stopped being an ancestor of `main` and the pull request conflicted in all three `daily_*.json`, which no code commit had touched. A second rebase would have replayed those seventeen onto main's tip and conflicted on each in turn. Resolved by merging, taking main's data with `checkout --theirs` and regenerating the catalogue; the three data files then showed as one line changed, `datasets/catalog.json` only. The setting is unset here, but it is a machine setting and a fresh clone elsewhere can carry it in again, which is why this is written down rather than fixed once. |
| 2026-12-24 | `generated` has one owner: the run that writes the datasets. Everything else that rebuilds the catalogue carries that run's stamp forward, and `catalog.build` has no default clock at all. The field was a day stale for an afternoon because a merge took main's data and the regeneration step was skipped -- every test passed, and the dashboard faithfully told every reader "synced 18h ago" over data an hour old. **No test can catch this class of fault**: the catalogue is the only thing in the tree that knows when the datasets were written, so there is nothing to check it against, and a wrong value reads exactly like a right one. Only giving the field a single owner closes it. The merge recipe in `ops/README.md` changed with it, from `python -m datagen datasets` -- which rebuilds the data from the local databases and would commit a regression on a clone a parse behind -- to `python -m datagen.catalog`, which touches no dataset. |
| 2026-12-25 | All the databases together stay smaller than the `blk*.dat` files they were built from. They are a way to ask the chain questions, and one that outgrows the chain has stopped choosing what it stores. It is a limit on the total, because single files vary around it. It already decides something: an index on the output each coin came from is the difference between 90% and 111%, so it is not built. |
| 2026-12-25 | Scripts are stored and addresses are derived. Replacing scripts with addresses was proposed to save room and to find reuse, and does neither: on ten sampled files the text took 2% to 75% more than the script, and about 1.8 million addresses in five files came from exactly as many scripts, so a repeated script is a repeated address. A bare public key has no address at all and would have been lost. |
| 2026-12-25 | The databases are rebuilt from the `.dat` files rather than converted. Spent coins mean reading every file again whatever is done with the old databases, so a conversion would be a second pass that adds nothing. |
| 2026-12-29 | An indicator starts from a question and not from what charting tools offer. It measures one property of a day, can be compared between years, is known when the day ends and repeats no other; Phase 13 holds the list. It is then compared with its own last year. **Not every property we can think of becomes one**: among hundreds, some would seem to predict the price by luck. |
| 2026-12-29 | An indicator is never removed for telling nothing about the price. That can only be known by comparing it with the price, and a list chosen that way makes every later test of it worthless. Meaning and repetition decide; the articles of Phase 14 find out the rest. |
| 2026-12-29 | "Can the price be predicted?" is a series of articles, and its first one says what would count. A share of right answers cannot: 70% loses money when the wrong 30% are the large moves, and 54% can be enough. The question is also narrowed to the price's own past and the chain, because that is all the data there is here. |
| 2026-12-29 | A trend indicator offered as a finished package was not taken: `trend_rate_21` and `trend_rate_50`, the daily change of a moving average, drawn half a window back in time. **It showed the future.** The value drawn on a day used the 10 or 24 days after it, so the 21-day line agreed with the direction of the next ten days 76% of the time, and 53% when dated on the day it was known. It is also only the change over 21 days divided by 21. Its line at zero was worth having and is in the explorer. |
| 2026-12-30 | The length behind an indicator is measured and not guessed, by how well the last days tell the same property of the days after. **Never by the price that follows**, which would pick the winners before the test. It is looked at again once a year, because the best length may change. |
| 2026-12-30 | The dashboard is about today, and the price is its only chart. The amounts, the bands, the addresses, the fees and the coins left it: two were hidden, the addresses were flat lines, and the explorer draws all of their series. What stays is the three figures, the price, the chance of a wide day and the earlier weeks like this one. A link to a chart that left is passed on to the explorer with its period, scale and commit, because published articles hold such links and are frozen. **A chart comes back when it answers a question worth asking every day.** |
