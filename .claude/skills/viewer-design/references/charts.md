# Charts

Library: the vendored, pinned ECharts at `viewer/lib/echarts.min.js`. These rules came out
of the mockup. Each one fixes a bug we actually saw.

## Picking the form

| Data | Form |
|---|---|
| One value per day (price, amount) | line, 1.5–2px, no symbols |
| Shares of a whole per day (value bands) | 100% stacked area, sequential ramp |
| One number that matters now | key-figure card, not a chart |
| Two measures with different units | two charts stacked, shared time axis, never a dual axis |
| A value spanning many orders of magnitude (price since 2010, BTC amounts) | log y-axis, and say "log scale" in the subtitle |

## Colours

ECharts does not read CSS variables, so resolve them at runtime. Use a hidden probe
element: set `probe.style.color = 'var(--accent)'` and read
`getComputedStyle(probe).color`. That also resolves `light-dark()`. Re-render all
charts when the theme changes: watch `data-theme` with a MutationObserver and
`prefers-color-scheme` with `matchMedia`.

- The primary series is `--accent`. A second line on a separate chart uses `--ink`.
- Ordered categories (the 8 value bands) interpolate `--ramp-lo` → `--ramp-hi` in
  band order. One hue, lightness changes only, never a rainbow. In light mode the
  small bands are light. In dark mode the order flips, so subtitles say
  "in order from 0–0.001 BTC to 1000+ BTC", not "lightest/darkest".
- Unordered categories (if we ever need them) get a fixed hue order defined
  once in the tokens. A series keeps its colour when filters change.
- Grid and axis lines are `--line`. Axis labels are `--muted`.
- The tooltip uses a `--panel` background, a `--line` border and `--ink` text.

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
- **No `sampling` on stacked series.** LTTB samples each series separately, so
  the stacks no longer line up and white holes appear. Also avoid `sampling` on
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
| Eight bands stacked, every day | 52,384 | 193 ms |
| Eight bands stacked, weekly | 7,496 | 33 ms |

A line may hold every day. **A stack may not.** The cost follows the points the
series holds rather than the points on screen: at a one-month window, with 240
points visible, a daily stack still spent 102 ms a step. `filterMode` cannot fix
that, because the data is still there.

So the stacked chart is bucketed to the window — monthly past about eight years,
weekly from one to eight, daily under two — aiming at one to two thousand buckets.
Sum the counts and divide once, so a band stays the share of its period's transactions;
averaging the daily shares would weight a quiet day like a busy one.

Keep roughly 7,500 points as the ceiling for a stack. Below that the measurement
bottoms out at 33 ms, which is two frames on a 60 Hz screen and the limit of what
a double `requestAnimationFrame` can see, not the limit of the chart.

## Layout inside a panel

- `grid: { left: 64, right: 16, top: 12, bottom: 28 }` for line charts.
- Stacked chart with a legend: the legend sits on top. Grid `top: 44` when wide,
  `top: 108` below 640px, where the legend wraps to 3–4 rows. Re-render when
  crossing 640px, not just `resize()`.
- Plot height: `clamp(220px, 32vw, 300px)` for lines and `clamp(300px, 34vw, 320px)`
  for the stacked chart.
- `animation: false`. Charts redraw on every zoom, and animation hides the data.
- A ResizeObserver on the page container calls `resize()` on every chart.

## Labels and accessibility

- Every chart has an `h2` title and a subtitle with units, period and scale.
- The plot container has `role="img"` and an `aria-label` that says what is plotted.
- Use a legend for 2 or more series. A single series gets no legend; the title names it.
- The tooltip formats values with units (`$47,470`, `1.04M BTC`, `7.1%`).
- Axis labels on log axes are compact (`10k`, `1M`).
- A table view or CSV link for each chart is planned (roadmap phase 2). Do not
  block on it, but do not design it out.
