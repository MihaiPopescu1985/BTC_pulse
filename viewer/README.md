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

So there is one table. `features/table.js` merges every published dataset, and
everything computed from the price, the amounts and the bands, onto one date
axis -- 115 series, on the union of the days rather than on the assumption that the
files agree about which days exist -- and keeps which file each series came out of, because that is the only
grouping that is true before anybody measures how they relate.

The list offers 59 of them: the twenty indicators that answer a question, and the
data they are made from. The other 56 repeated one of those or answered no
question, and left the list. They are still computed, because a shared link
names the series it draws: such a link goes on drawing them, and the page says
which series in the list is the most alike. `features/retired.js` holds them.

What the views were are named selections over that table:

| Selection | Draws |
|---|---|
| Price | the close under its moving averages |
| Candles | open, high, low and close, with the swing overlay on them |
| Amounts | every output of every transaction, summed per day |
| Value bands | transactions per day in each of eight value bands |
| Fees | the fee rate half of a day's transactions paid or less |
| Coins | how many coins each day created and how many it spent |
| Bitcoin held | how much the addresses of each band hold together |

A selection is a starting point, not a boundary: pressing one replaces what is
picked, and then anything else in the table can be added to it.

To add one: write it into the `SELECTIONS` list in `features/table.js`. A
selection is data -- an id, a label, a sentence, and either the series it names
or the group it takes whole -- and nothing else has to change, because the
buttons, the link and the pressed state are all worked out from it.

```js
{
  id: "example",
  label: "Example",
  about: "A sentence, which the button carries as its title.",
  series: ["close", "sma_20"],   // or: group: "on-chain"
}
```

A name the table does not hold is left out rather than drawn as an empty line,
so a selection survives a feature being renamed and says less instead of saying
nothing.

## The link is the view

Every page writes what it is showing into the address bar and reads it back on
the way in, so a view can be sent to somebody. `url-state.js` is where that
lives, and it is pure: the round trip is tested without a browser, and the page
owns `history.replaceState`.

A parameter is described once -- how it reads, and whether it is a list -- and
a page names the parameters it has. The dashboard holds its period, the
scale and the window the similarity search asks about; the explorer holds its period, its series, the layout, the two
overlays and whether the series are drawn against the past year. Both hold `data`, the commit the datasets are read from. Anything at
its default is left out, so a short link means nothing was chosen and a long
one means something was.

The dashboard once drew six charts, and articles and copied links still name
them. It draws the price. `moved.js` turns a link to another one into the
explorer's link to the same series, with its period, scale and commit, and the
page sends the reader there.

The explorer's series are the awkward ones: they are worked out in the browser
from files `url-state.js` never reads, and the table that could check them does
not exist when the link does. So a name is taken as written and the page says
which ones it could not find. `candles` is the candlestick, which is not a
series in the table at all but four of them drawn as one.

The scale is in that link too, and means something slightly different here
than on the dashboard: there it is an instruction, because a price can always
take a log axis. Here it is a preference. A log axis
has no zero and most of this table reaches one -- a z-score is signed by
construction, a return is negative half the time -- so each chart does what it
can with it and its subtitle names what it did and which series stopped it. A
count or an amount does not stop it: zero there means there was none, and the
day is a gap. A share is always drawn from 0 to 1, because where it sits between
the two is what it says. Where a line goes either side of zero, zero is drawn.

"Against the past year" draws every picked series as the percent of the 365
days before it on which the value was lower. They all have one unit then, so
they share one axis, always from 0 to 100 and never log. The candles are four
prices a day and are left out, with a sentence that says so.

`pin.js` is the other half: "Copy link" pins a link to the commit the data came
from, by asking GitHub for it at the moment of the click and not before, and a
page opened from such a link says so in a banner and offers the way back to the
live data.

## Everything is computed here

No view reads a file that something else had to produce first. The five of them
need only the published datasets, so the page works the same from a local
server and from a static host, and a chart cannot be stale relative to the data
it is drawn from.

The features live in `features/`:

| Module | What it works out |
|---|---|
| `series.js` | the rolling primitives: windowed mean, population spread, slope, extremes, exponential mean |
| `past.js` | a day against the year before it: on what share of those days the value was lower |
| `questions.js` | the question each of the twenty indicators answers, and how to read it |
| `retired.js` | the series that left the list and are still drawn from a link, and what is most like each |
| `price.js` | 67 descriptive features from the daily OHLCV |
| `swings.js` | swings, by a ZigZag whose reversal threshold moves with volatility |
| `onchain.js` | concentration and z-score measures from the two on-chain datasets |
| `chain.js` | how the chain is used, by the week: bitcoin moved, transactions, the share of large ones, splitting and merging, and who holds |
| `table.js` | all of them merged onto one date axis, with the named selections |

They were checked against an independent implementation, day by day and column
by column: all 52 price features, all 13 on-chain features, and all 593 swings
agreed to the last digit the comparison could see. The four moving averages
came later, when the view that drew them was folded into the features, and
were not part of that comparison. Nor were the ten after them, from `day_range`
to `relative_volume_21`; those, and `wild_falls_21`, were compared with numpy, on every day of the
published prices, and agreed. So were the six in `chain.js`, on every day of the
chain.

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
  `acf` -- which takes `of`, either `returns` or `absolute_returns` --
  `volatility`, `shares`, a bar for each group the analysis counted,
  `years`, a bar for each year with the fitted line over them, `lengths`,
  a bar for each length of history with what luck alone leaves, `needed`,
  how often each kind of predictor has to be right, `tries`, the money of the
  best of so many tries, on a log axis, `calls`, how often a day was large
  after each call of a rule, `weekdays`, the seven days against their week,
  a small chart for each measure, `agreement`, how well each length says
  what the next days are like, `pairs`, how many pairs of indicators are how
  alike, `nextday`, what the price and the chain say about each other's next
  day, `gains`, how much smaller an error gets with something more known,
  with its range -- these two take `of`, either `how_far` or `which_way` --
  `felt`, how strongly each measure feels a hidden force, `of` the `market` or
  the `chain`, `storm`, the average strength of the days around a storm's
  peak, `moments`, two lists of strange days on one line of time, and `news`,
  how many days of two kinds had how much news before them. A result chart
  takes no window, because the window is the one
  the analysis ran over, and defaults to a linear axis, because a density and
  a percentage both sit inside one order of magnitude.

  No chart in an article zooms: the period is the author's, and it is part of
  the sentence around it. One drawn from the datasets carries a link to the
  same window, where it can be moved: the price on the dashboard, and the other
  charts in the explorer, which the dashboard passes them on to. One drawn from the
  results does not: there is nothing to move, and no other chart that shows the
  same thing.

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

Five pages, sharing the tokens, the data layer and one header. Two of them
are documents rather than programs: an article and the catalogue are written
offline and committed, and what they state is in their markup.

```
index.html        the dashboard
articles.html     the list of articles, each linking to the folder it lives in
article.html      one article, named by ?a=<slug>, assembled in the browser.
                  An article's own address is `articles/<slug>/`, where the
                  page is written offline and committed; this is the second
                  address, kept because things already point at it
explore.html      the explorer: any series against any other
catalog.html      what each dataset holds. Not written here and not edited
                  here: `datagen` writes it from the catalogue beside the
                  data, each time it publishes, and a test regenerates it

base.css          what every page is made of: the frame, the type, the header,
                  controls, panels; imports tokens.css
tokens.css        the only place a colour is written
dashboard.css     key figures, the forecast's sentence, the search's table
articles.css      the full-width column, the list, a figure, the video facade
catalog.css       one panel per dataset, and the long addresses in them
explore.css       the explorer's own sizes: the picker, the filter, the plot;
                  the one page that fills the window rather than a column

data.js           fetching, parsing and validating the datasets
url-state.js      the URL, which is the whole view state, for both of the
                  pages that have one
moved.js          where a link to a chart the dashboard no longer draws goes
periods.js        the period presets and their arithmetic
buckets.js        grouping days into weeks and months for the charts of bands
bands.js          the stacked chart's points, and the tooltip that reads them
forecast.js       the chance of the day, and its score beside two simpler rules
similar.js        earlier windows whose candles resembled a chosen one,
                  and the sentence that says what was ranked against what
snapshot.js       which commit the live datasets came from
pin.js            the link that pins a view to that commit, and the banner a
                  pinned page carries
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
theme-switch.js   the switch alone, for a page that is only a document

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
