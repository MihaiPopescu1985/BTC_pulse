# viewer

The charts. Plain static files: no build step, no bundler, no transpiler, so the
same files that run from a local server are the ones a static host serves.

```bash
# from the workspace root, because the page reaches ../datasets/
python3 testkit/serve.py
# then open http://127.0.0.1:8000/viewer/

# any static server works; this one only adds Cache-Control: no-store, so
# an edited module is never served from the browser's cache
```

The document root has to be the workspace root. The page fetches
`../datasets/*.json` by relative path, so serving `viewer/` on its own leaves
the data outside the root and every chart empty.

Published at <https://mihaipopescu1985.github.io/BTC_pulse/viewer/>, from the
repository itself: Pages serves `main` at its root, so the committed files are
the served ones and there is no build to go stale.

The empty `.nojekyll` at the workspace root is what guarantees that. Without
it, serving a branch runs the files through Jekyll, which copies most of them
but drops anything whose name starts with `_` or `.` -- so a future
`_shared.js` or `.well-known/` would be missing from the published site while
being present in the repository, with nothing to say why. The file makes Pages
copy the tree verbatim instead.

Relative paths are the whole configuration. There is no base URL to set, which
is why the same files work under `/viewer/` locally and under
`/BTC_pulse/viewer/` on Pages: `../datasets/` resolves next to the page in
both.

## One table, and selections over it

The explorer held five views, one per subject, each loading its own files and
building its own chart. A view boundary is a boundary a chart cannot cross: a
price feature and an on-chain amount were never in the same payload, so they
could not be drawn against each other, which is the one thing the page is for.

So there is one table. `features/table.js` merges the three datasets and
everything computed from them onto one date axis -- 78 series, on the union of
the days rather than on the assumption that the files agree about which days
exist -- and keeps which file each series came out of, because that is the only
grouping that is true before anybody measures how they relate.

What the views were are named selections over that table:

| Selection | Draws |
|---|---|
| Price | the close under its moving averages |
| Candles | open, high, low and close, with the swing overlay on them |
| Amounts | every output of every transaction, summed per day |
| Value bands | transactions per day in each of eight value bands |
| On-chain shape | what the published counts say about how a day was distributed |

A selection is a starting point, not a boundary: pressing one replaces what is
picked, and then anything else in the table can be added to it.

To add one: write the module, then name it in the `VIEWS` list in `app.js`.
Nothing else needs to change -- the tab row, the chrome and the series panel are
driven from what the module exports.

```js
export const id = "example";
export const label = "Example";          // the tab
export const title = "What this shows";
export const description = "A sentence for the sidebar.";

export async function load() { /* fetch and validate */ }
export function buildOption(data) { /* return an ECharts option */ }
```

An explorer view exports `explorer = true`, `defaultSelection` and
`seriesNames(payload)` instead of `buildOption`, and may add `hasSwings` or
`acceptsFile`.

## Everything is computed here

No view reads a file that something else had to produce first. The five of them
need only the three published datasets, so the page works the same from a local
server and from a static host, and a chart cannot be stale relative to the data
it is drawn from.

The features live in `features/`:

| Module | What it works out |
|---|---|
| `series.js` | the rolling primitives: windowed mean, population spread, slope, extremes, exponential mean |
| `price.js` | 56 descriptive features from the daily OHLCV |
| `swings.js` | swings, by a ZigZag whose reversal threshold moves with volatility |
| `onchain.js` | concentration and z-score measures from the two on-chain datasets |
| `table.js` | all of them merged onto one date axis, with the named selections |

They were checked against an independent implementation, day by day and column
by column: all 52 price features, all 13 on-chain features, and all 593 swings
agreed to the last digit the comparison could see. The four moving averages
came later, when the view that drew them was folded into the features, and
were not part of that comparison.

## Articles

Articles are not in here. They live in `articles/` at the root of the
repository, one folder per article, holding the text and the analysis that
produced its figures together -- the viewer reads `../articles/<slug>/article.md`
the same way it reads `../datasets/`. `AGENTS.md` carries the rules an article
follows; what this page needs from one is its header, between `---` rules, read
in the browser because there is no build step. A key the header does not know
is a failure rather than something skipped.

```markdown
---
# A comment is a line of its own: anything after a value is part of the value.
# `status` is draft or published. `video` is optional, and an id, never a URL.
# `poster` is the still shown in its place until the reader presses play: a bare
# file name in this article's own folder, because it goes into a URL.
# `data` is required of a published article; a draft whose analysis has not run
# leaves it out rather than naming a commit it was never checked against.
title: How to check a number on this site
date: 2026-12-15
status: draft
summary: One sentence, shown in the list.
data: 1d757a8206342e15116049ee8c24834ed0a04729
video: dQw4w9WgXcQ
poster: still.webp
---
```

An article that names a video shows a still with a play button, and builds the
`youtube-nocookie` iframe only when that button is pressed. The still is served
from the article's folder and never from `i.ytimg.com`: a thumbnail fetched
from Google is Google being contacted on load, which is the thing the facade
exists to prevent. Without a `poster` the frame says what it is in words
instead, and still contacts nobody.

`articles/index.json` is the list page's whole input: it holds the published
articles and a draft is simply not in it. The status in the header is where the
answer lives, and a test holds the two together in both directions. A draft is
still reachable by its URL, and says `Draft.` in its byline when it is.

Three things an article may write that ordinary Markdown does not:

- **A figure it cites**, as `` `#numbers.excess_kurtosis 2` ``, read out of the
  `results.json` its own analysis wrote. The key is the name the analysis gave
  the figure, and a step may be a position where the analysis wrote a list --
  `#charts.largest_moves.0.day`. After the key may come a format -- `percent`,
  `count`, `date`, `sci` -- and a number of decimals, in either order. How much of a measured value to
  show is the sentence's business, so a citation with neither asks for the
  value as it was written. A key that names nothing is visible in the text and
  fails a test. `article-results.js` is where this lives, and the results are
  fetched only by an article that cites them.
- **A ```chart block**, holding JSON, replaced by a chart where it stands:

  ```json
  {"chart": "bands", "from": "2017-08-17", "to": "2026-12-12"}
  ```

  A chart is drawn from one of two places, and what a block may say depends on
  which. From the **datasets**: `price`, `amounts`, `bands`, with optional UTC
  days in `from` and `to`, and `scale` of `log` or `linear`. From the article's
  **own results**: `distribution`,
  `acf` -- which takes `of`, either `returns` or `absolute_returns` -- and
  `volatility`. A result chart takes no window, because the window is the one
  the analysis ran over, and defaults to a linear axis, because a density and
  a percentage both sit inside one order of magnitude.

  No chart in an article zooms: the period is the author's, and it is part of
  the sentence around it. One drawn from the datasets carries a link to the
  same window on the dashboard, where it can be moved. One drawn from the
  results does not: there is nothing to move, and no chart on the dashboard
  that shows the same thing.

- **A ```method block**, replaced by the function it names, folded away:

  ```json
  {"method": "shape"}
  ```

  The code is cut out of the `analysis.py` committed beside the article -- the
  file that ran and wrote the results -- at the `def` in the first column and
  up to the next thing in the first column, which is where Python already says
  a function ends. Nothing is reformatted or highlighted, and the summary names
  the file and the lines, so a reader can find the same bytes in the
  repository. Retyping the code into the prose would let the two drift apart
  invisibly: prose showing code that no longer matches the analysis reads
  exactly like prose showing code that does.

Links into the dashboard are written plainly, as
`index.html?from=…&charts=bands`, and the article's own `data:` commit is added
to them when the page is built. No sha is ever typed into prose.

## Layout

Four pages, sharing the tokens, the data layer and one header.

```
index.html        the dashboard
articles.html     the list of articles
article.html      one article, named by ?a=<slug>
explore.html      the explorer: any series against any other

base.css          what every page is made of: the frame, the type, the header,
                  controls, panels; imports tokens.css
tokens.css        the only place a colour is written
dashboard.css     key figures, controls, chart panels, the search's table
articles.css      the full-width column, the list, a figure, the video facade
explore.css       the explorer's shell: a column of controls beside the
                  charts they govern, the one page that fills the window

data.js           fetching, parsing and validating the three datasets
url-state.js      the URL, which is the whole view state
periods.js        the period presets and their arithmetic
buckets.js        grouping days into weeks and months for the stack
bands.js          the stacked chart's points, and the tooltip that reads them
similar.js        earlier windows whose candles resembled a chosen one,
                  and the sentence that says what was ranked against what
snapshot.js       which commit the live datasets came from
articles.js       an article's header, the list of them, links out of one
article-results.js  the figures an article cites, out of its own results
article-charts.js the charts an article asks for in the middle of its text
article-method.js the analysis's own functions, cut out of the file that ran
article-beats.js  an article as a sequence of frames, derived from it
article-stage.js  presentation mode: the frame, the keys and the bar, the two shapes
plots.js          what a chart looks like, for every page that draws one
result-plots.js   the chart kinds an article's own results are drawn as
theme.js          light and dark, and keeping which one
theme-boot.js     that choice, applied before the first paint

dashboard.js      the dashboard page
articles-page.js  the list page
article-page.js   one article page
app.js            the explorer page

features/         the explorer's computations, and the table they merge into
charts.js         the pieces the explorer assembles charts from
lib/              ECharts 5.4.3 and marked 18.4.1, vendored
tests/
```

Everything above the three page modules takes values and returns values, with
no reference to the document or to ECharts, which is what lets it be tested
without a browser. `plots.js` is the one exception, and only because it has to
be: ECharts cannot read a CSS variable, so the colours are read off a hidden
element at the moment a chart is built. The page modules are the wiring, and they are tested by
being mounted against stubs -- see `tests/helpers/page.js`.

## Tests

```bash
cd viewer && node --test tests/
```

No dependencies; `node --test` ships with Node. `package.json` is three lines
and exists only to tell Node that `.js` here means an ES module, which is what
the browser already assumes from `<script type="module">`. It is not a build
step and brings in nothing to install.

What the tests cover is the part that can be wrong quietly: which values count
as missing, that a window short of its width yields nothing rather than a
partial average, that the spread divides by n and not n-1, that a slope is read
forwards, that candlesticks come out in ECharts' `[open, close, low, high]`
order, that a series which is not a price gets its own axis, and that a swing
runs from the right pivot to the right pivot.

The pages' own markup is read as text as well, across all three at once,
because a thing written in HTML and never touched again is a thing no mounted
page can check: that is how a chart's label came to describe data it had
stopped holding.

Rendering is not tested, because it needs a browser to mean anything. Open the
page.
