# Charts

Library: the vendored, pinned ECharts at `viewer/lib/echarts.min.js`. These rules came out
of the mockup. Each one fixes a bug we actually saw.

## Picking the form

| Data | Form |
|---|---|
| One value per day (an amount) | line, 1.5–2px, no symbols |
| Four values per day (the price: open, high, low, close) | candles, hollow up and filled down, both outlined `--accent` |
| One value per period, per category (the 8 value bands) | one line per band, sequential ramp, log y |
| One number that matters now | key-figure card, not a chart |
| Two measures with different units | two charts stacked, shared time axis, never a dual axis |
| A value spanning many orders of magnitude (price since 2010, BTC amounts) | log y-axis, and say "log scale" in the subtitle |

A log axis rounds its ends out to whole powers of ten unless it is told not
to. A line survives that; a candle does not, because all a candle says is how
tall it is and where its body sits inside that. Sixty days of a price that
moved by a third occupied a fifth of the panel before `fitted()` in `plots.js`
gave both ends of the axis the data on screen plus 6% -- as a ratio on a log
axis, as a distance on a linear one. It follows the zoom, because ECharts
hands those callbacks the extent that is still visible.

## Colours

ECharts does not read CSS variables, so resolve them at runtime. Use a hidden probe
element: set `probe.style.color = 'var(--accent)'` and read
`getComputedStyle(probe).color`. That also resolves `light-dark()`. Re-render all
charts when the theme changes: watch `data-theme` with a MutationObserver and
`prefers-color-scheme` with `matchMedia`.

- The primary series is `--accent`. A second line on a separate chart uses `--ink`.
- Candles carry up and down by **fill, not by hue**: hollow (`--panel` showing
  through) for a day that closed above its open, filled for one that did not,
  both outlined in `--accent`. Red and green are the convention and are not
  available -- there is no red and no green among the tokens, and a chart may
  not invent a colour. Fill also survives being colourblind and being printed.
- Ordered categories (the 8 value bands) interpolate `--ramp-lo` → `--ramp-hi` in
  band order. One hue, lightness changes only, never a rainbow. In light mode the
  small bands are light. In dark mode the order flips, so subtitles say
  "in order from 0–0.001 BTC to 1000+ BTC", not "lightest/darkest".
  Eight lines of one hue are harder to tell apart than eight stacked areas of
  it were, which the legend and the tooltip carry: the bands are read one or
  two at a time, by switching the rest off.
- Unordered categories (if we ever need them) get a fixed hue order defined
  once in the tokens. A series keeps its colour when filters change.
  **The explorer asked for this and was answered the other way**, 2026-12-19:
  its overlaid lines take the ramp, with a floor so that no line starts at the
  light end, which is the ground the running day is shaded in. The cost is that
  a series changes shade when another joins it. Six new hues would have bought
  that stability at the price of a louder site, and this page is read one or
  two series at a time, with a legend naming every line and a hover that dims
  the rest.
- Grid and axis lines are `--line`. Axis labels are `--muted`.
- The tooltip uses a `--panel` background, a `--line` border and `--ink` text.

## What an explorer may do that a dashboard may not

The dashboard answers fixed questions, so every rule above is an instruction
there. The explorer lets a reader put any series against any other, and some
rules bend:

- **Rule 4, one y-axis per chart.** Its overlay is the point of the page: a
  reader picks two series to see whether they move together. **The unit decides
  which axis a series goes on, and nothing else** (2026-12-19). Series in one
  unit are comparable and share a scale; series in different units are not, and
  an axis shared between them means nothing. One unit is one axis, two units
  are two, and a third cannot be separated by a chart with two sides -- those
  are drawn together and the subtitle says so and names Stack, which is rule 4
  on demand.
  This replaced a list of four names, `open high low close`, which was wrong
  both ways at once: a moving average of the close is in the close's unit and
  was pushed to a second axis scaled on its own, so the line a reader draws to
  see where the price sits against it sat wherever its own range put it; and a
  price beside an on-chain amount shared one axis, drawing bitcoin against a
  dollar scale. The candlestick is in whatever its close is in.
  A series whose unit is not recorded shares one group with the others like it
  rather than claiming an axis: a gap in the records is not a reason to
  rearrange a chart, and the subtitle already says the records are short.
  Two series of the same unit but different magnitudes still flatten the
  smaller one. That is what is left of this question, and a rebased index is
  the candidate answer.
- **The scale is a preference, not an instruction.** A log axis has no zero and
  most of that table reaches one: a z-score is signed by construction, a return
  is negative half the time. So "log" is what the reader would like, each chart
  does what it can with it, and the subtitle names what it did and which series
  stopped it.
- **Zero is a gap on a log axis only where it means there was none**: a count,
  an amount, a fee. The unit says so (`none` in `features/units.js`) and the
  subtitle names the series. A run of no days or a candle with no shadow is a
  measurement, so it keeps its chart linear.
- **Zero is drawn where a line goes either side of it**, and nowhere else: on a
  price it would say nothing. Two axes that both have a zero have it at two
  heights, so then neither is drawn, and stacking shows each its own.
- **Every chart there is fitted, lines included.** A log axis left alone rounds
  out to whole powers of ten. The dashboard fits only its candles, a line being
  a shape either way -- which holds for one line spanning decades and not for
  five moving averages of one price, which sat in the top fifth of the panel.

## Shared time axis and zoom

```js
xAxis: { type: 'time', min: FIRST_DAY, max: LAST_DAY }   // identical on every chart
dataZoom: [{ type: 'inside', xAxisIndex: 0,
             filterMode: isLineChart ? 'filter' : 'none' }]
tooltip:  { trigger: 'axis', axisPointer: { type: 'line' } }
axisPointer: { link: [{ xAxisIndex: 'all' }] }
// after init:
for (const c of charts) c.group = 'btc'; echarts.connect('btc');
```

- `filterMode: 'filter'` on line charts lets the y-axis (log included) rescale
  to the zoomed period. With `'none'`, a 1-year view of price stays squashed
  between 1k and 1M.
- **No `sampling` on the bands.** LTTB samples each series separately, so eight
  bands no longer agree about which periods exist. Also avoid `sampling` on
  zoomable lines with `filterMode: 'none'`: it samples the full range and a
  1-year view ends up with about 60 points. About 6500 daily points render fine
  on a line without sampling. A stack of eight does not: see below.
- The x range on screen is the source of the URL state `?from=…&to=…`.
  Presets (1M, 3M, 1Y, 4Y, All) count back from the last complete day.

## How much a chart may hold

Measured, not guessed (roadmap 1.3, on a 1443px 8-core laptop):

| Series | Points | Cost of one zoom step |
|---|---|---|
| Two lines, every day | 9,953 | about 11 ms |
| Eight bands, every day | 52,384 | 193 ms |
| Eight bands, weekly | 7,496 | 33 ms |

Two lines may hold every day. **Eight may not.** The cost follows the points the
series hold rather than the points on screen: at a one-month window, with 240
points visible, eight daily bands still spent 102 ms a step. `filterMode` cannot
fix that, because the data is still there. (Measured while the bands were a
stack. Unstacking removes the reason for `filterMode: 'none'`, not the cost of
the points, so the ceiling stands until it is measured again.)

So the bands are bucketed to the window — monthly past about eight years, weekly
from one to eight, daily under two — aiming at one to two thousand buckets. The
counts are summed per bucket, which is what the axis then shows: the period is
part of the measure, so the subtitle names it and a reader zooming in sees every
line step down together.

Keep roughly 7,500 points as the ceiling. Below that the measurement bottoms out
at 33 ms, which is two frames on a 60 Hz screen and the limit of what a double
`requestAnimationFrame` can see, not the limit of the chart.

## Layout inside a panel

- `grid: { left: 64, right: 16, top: 12, bottom: 28 }` for line charts.
- The bands chart, which has a legend: the legend sits on top. Grid `top: 44`
  when wide, `top: 108` below 640px, where the legend wraps to 3–4 rows.
  Re-render when crossing 640px, not just `resize()`. Its left gutter is wider
  than a line chart's, because a count runs to seven figures where a percentage
  ran to four.
- Plot height: `clamp(220px, 32vw, 300px)` for lines and `clamp(300px, 34vw, 320px)`
  for the bands chart.
- `animation: false`. Charts redraw on every zoom, and animation hides the data.
- A ResizeObserver on the page container calls `resize()` on every chart.

## Labels and accessibility

- Every chart has an `h2` title and a subtitle with units, period and scale.
- The plot container has `role="img"` and an `aria-label` that says what is plotted.
- Use a legend for 2 or more series. A single series gets no legend; the title names it.
- **The unit goes in the subtitle and the tooltip. The axis stays bare.**
  Decided 2026-12-19, when the explorer gave every series a unit. An axis label
  carrying one is wide where there is least room: `100k USDT` at 400px costs
  the plot more than it tells a reader who has the subtitle above it. The
  tooltip is where somebody is reading one value, so it is where the unit has
  to be.
- **A dimensionless series gets no unit beside its number.** A z-score, a share
  of a range, a ratio of two prices: a word after the figure there is a unit
  invented to fill the space. The subtitle says what it means instead.
- **The price is quoted in USDT, never in dollars.** The dataset is Binance's
  `BTCUSDT` pair, so the quote is a dollar-pegged token that has not always
  held its peg. Every page drawing that price says the same thing about it, or
  the site contradicts itself about one number. `volume` in the same file is
  the base asset: bitcoin traded, not money.
- The unit is declared beside the computation that produced it, in
  `features/units.js` and the `UNITS` tables that use its keys, never guessed
  from a name: `atr` and `atr_pct` differ by a division.
- **A tooltip number is not an axis number.** `compact` exists so an axis is not
  a wall of digits; `precise` exists because a tooltip appears when somebody is
  checking one day, and `41.5k` is not that value.
- Axis labels on log axes are compact (`10k`, `1M`).
- A table view or CSV link for each chart is planned (roadmap phase 2). Do not
  block on it, but do not design it out.
