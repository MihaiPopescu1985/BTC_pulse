import { test } from "node:test";
import assert from "node:assert/strict";
import { unitSuffix } from "../features/units.js";

import {
  axesFor,
  CANDLESTICK_LABEL,
  candlestickSeries,
  daysIn,
  hasCandlestick,
  lineColours,
  numbers,
  optionBase,
  overlayOption,
  pulseTheme,
  scaleFor,
  seriesTooltip,
  unitsFor,
  singleSeriesOption,
  swingSeries,
  windowFor,
} from "../charts.js";
import { ramp, ZOOM_KEY } from "../plots.js";

const PAYLOAD = {
  dates: ["2024-01-01", "2024-01-02", "2024-01-03"],
  series: {
    open: [10, 11, 12],
    high: [12, 13, 14],
    low: [9, 10, 11],
    close: [11, 12, 13],
    ONCHAIN_VOL_Z: [0.5, -0.2, 1.1],
    sma_2: [10.5, 11.5, 12.5],
    daily_amount: [900, 1100, 1000],
  },
  // What the real table carries, and what the axes are now decided by.
  units: {
    open: "usdt", high: "usdt", low: "usdt", close: "usdt", sma_2: "usdt",
    ONCHAIN_VOL_Z: "sd",
    daily_amount: "btc",
  },
};

const seriesNamed = (option, name) => option.series.find((series) => series.name === name);

/* The options carry resolved colours now, so building one reads the tokens off
 * the page. Enough of a page for that probe, with each token answering for
 * itself, so an assertion about a colour names the token and not a value. */
globalThis.document = {
  createElement: () => ({ style: {} }),
  body: { style: {}, appendChild() {} },
};
globalThis.getComputedStyle = (node) => ({
  color: node.style?.color ?? "",
  fontFamily: "Manrope",
});

test("a non-finite value becomes null so the line breaks instead of dropping to zero", () => {
  assert.deepEqual(numbers([1, NaN, 3, Infinity, null]), [1, null, 3, null, null]);
});

test("candlesticks are ordered open, close, low, high for ECharts", () => {
  // Any other order silently draws the wrong body and wicks.
  assert.deepEqual(candlestickSeries(PAYLOAD).data[0], [10, 11, 9, 12]);
});

test("a payload without the four price columns offers no candlestick", () => {
  assert.equal(hasCandlestick({ dates: [], series: { close: [] } }), false);
  assert.equal(hasCandlestick(PAYLOAD), true);
});

test("a series that is not a price gets its own axis beside the candlestick", () => {
  const option = overlayOption([CANDLESTICK_LABEL, "ONCHAIN_VOL_Z"], PAYLOAD);
  assert.ok(Array.isArray(option.yAxis), "a second axis should have been added");
  assert.equal(seriesNamed(option, "ONCHAIN_VOL_Z").yAxisIndex, 1);
});

test("prices share the candlestick's axis rather than getting a second one", () => {
  // close on its own axis would be drawn against a different scale from the
  // candles it is part of.
  const option = overlayOption([CANDLESTICK_LABEL, "close"], PAYLOAD);
  assert.ok(!Array.isArray(option.yAxis), "no second axis should have been added");
  assert.equal(seriesNamed(option, "close").yAxisIndex, 0);
});

test("a moving average sits against the candles it is an average of", () => {
  // The whole reason anybody draws one. The old rule listed four names, and
  // sma_2 was not among them, so it went to a second axis scaled on its own
  // and sat wherever its own range put it.
  const option = overlayOption([CANDLESTICK_LABEL, "sma_2"], PAYLOAD);
  assert.ok(!Array.isArray(option.yAxis), "an average of the close is in the close's unit");
  assert.equal(seriesNamed(option, "sma_2").yAxisIndex, 0);
});

test("series in one unit share one axis, however many of them there are", () => {
  const option = overlayOption(["close", "sma_2"], PAYLOAD);
  assert.ok(!Array.isArray(option.yAxis), "two prices do not need two scales");
  assert.equal(option.series.length, 2);
});

test("two units are two axes, candlestick or no candlestick", () => {
  // The old rule split only when the candles were drawn, so a z-score beside
  // a price shared the price's scale and was drawn flat against it.
  const option = overlayOption(["close", "ONCHAIN_VOL_Z"], PAYLOAD);
  assert.ok(Array.isArray(option.yAxis));
  assert.equal(option.yAxis.length, 2);
  assert.equal(seriesNamed(option, "close").yAxisIndex, 0);
  assert.equal(seriesNamed(option, "ONCHAIN_VOL_Z").yAxisIndex, 1);
  assert.equal(option.yAxis[1].position, "right");
});

test("the left axis is the unit that was picked first", () => {
  const option = overlayOption(["ONCHAIN_VOL_Z", "close"], PAYLOAD);
  assert.equal(seriesNamed(option, "ONCHAIN_VOL_Z").yAxisIndex, 0);
  assert.equal(seriesNamed(option, "close").yAxisIndex, 1);
});

test("three units cannot be held apart by two sides, so they share one", () => {
  // Drawn rather than refused, and the sentence under the chart is where the
  // reader is told that stacking gives each series its own.
  const option = overlayOption(["close", "ONCHAIN_VOL_Z", "daily_amount"], PAYLOAD);
  assert.ok(!Array.isArray(option.yAxis));
  assert.equal(axesFor(["close", "ONCHAIN_VOL_Z", "daily_amount"], PAYLOAD).units, 3);
});

test("a payload that declares no units keeps the one axis it had", () => {
  // A gap in the records is not a reason to rearrange the chart over it.
  const bare = { dates: PAYLOAD.dates, series: PAYLOAD.series };
  const option = overlayOption(["close", "ONCHAIN_VOL_Z"], bare);
  assert.ok(!Array.isArray(option.yAxis));
});

test("asking for the candlestick on a payload that has no OHLC draws nothing for it", () => {
  const thin = { dates: ["2024-01-01"], series: { x: [1] } };
  const option = overlayOption([CANDLESTICK_LABEL, "x"], thin);
  assert.equal(seriesNamed(option, CANDLESTICK_LABEL), undefined);
  assert.equal(option.series.length, 1);
});

const SWINGS = [
  { start_date: "2024-01-01", end_date: "2024-01-03", direction: "up" },
  { start_date: "2024-01-02", end_date: "2024-01-03", direction: "down" },
];

test("an upswing runs from the low at its start to the high at its end", () => {
  const [up] = swingSeries(PAYLOAD, [SWINGS[0]]);
  assert.equal(up.name, "Swings up");
  assert.deepEqual(up.data[0], ["2024-01-01", 9]);
  assert.deepEqual(up.data[1], ["2024-01-03", 14]);
});

test("a downswing runs from the high at its start to the low at its end", () => {
  const [down] = swingSeries(PAYLOAD, [SWINGS[1]]);
  assert.deepEqual(down.data[0], ["2024-01-02", 13]);
  assert.deepEqual(down.data[1], ["2024-01-03", 11]);
});

test("each swing ends in a null so consecutive swings do not join up", () => {
  const [up] = swingSeries(PAYLOAD, [SWINGS[0]]);
  assert.equal(up.data[2], null);
});

test("a swing whose dates are not in the payload is skipped, not misplaced", () => {
  const series = swingSeries(PAYLOAD, [
    { start_date: "1999-01-01", end_date: "2024-01-03", direction: "up" },
  ]);
  assert.deepEqual(series, []);
});

test("pivot markers appear only when asked for", () => {
  assert.equal(swingSeries(PAYLOAD, SWINGS, false).length, 2);
  assert.equal(swingSeries(PAYLOAD, SWINGS, true).length, 4);
});

test("no swings means no overlay series rather than an empty one", () => {
  assert.deepEqual(swingSeries(PAYLOAD, []), []);
  assert.deepEqual(swingSeries(PAYLOAD, null), []);
});

test("the overlay leaves swings out when none were handed to it", () => {
  const option = overlayOption([CANDLESTICK_LABEL], PAYLOAD, { swings: null });
  assert.equal(seriesNamed(option, "Swings up"), undefined);
});

test("one chart per series hides the legend and plots exactly one thing", () => {
  // No legend and no title: with one series in it, both would say the series
  // name, and the panel's own heading says it already.
  const option = singleSeriesOption("close", PAYLOAD);
  assert.equal(option.legend.show, false);
  assert.equal(option.series.length, 1);
  assert.equal(option.title, undefined);
});


/** The same build with the tokens answering differently, which is what a
 *  reader pressing the switch does to the page under a chart. */
function inMode(mode, build) {
  const before = globalThis.getComputedStyle;
  globalThis.getComputedStyle = (node) => ({
    color: `${mode}:${node.style?.color ?? ""}`,
    fontFamily: "Manrope",
  });
  try {
    return build();
  } finally {
    globalThis.getComputedStyle = before;
  }
}

test("the chart chrome is the page's colours, read when it is built", () => {
  // ECharts cannot read a CSS variable, so a colour that reaches a chart is
  // fixed at the moment it is built. Written down instead of read, these would
  // come out the same in both modes and the charts would keep the mode the
  // page was first opened in while everything around them moved.
  const light = inMode("light", () => pulseTheme());
  const dark = inMode("dark", () => pulseTheme());

  assert.equal(light.textStyle.color, "light:var(--ink)");
  assert.equal(light.valueAxis.axisLabel.color, "light:var(--muted)");
  assert.equal(light.valueAxis.splitLine.lineStyle.color, "light:var(--line)");
  for (const [name, read] of [
    ["the text", (theme) => theme.textStyle.color],
    ["the legend", (theme) => theme.legend.textStyle.color],
    ["the axis labels", (theme) => theme.categoryAxis.axisLabel.color],
    ["the split lines", (theme) => theme.valueAxis.splitLine.lineStyle.color],
    ["the tooltip", (theme) => theme.tooltip.backgroundColor],
    ["the zoom slider", (theme) => theme.dataZoom.backgroundColor],
  ]) {
    assert.notEqual(read(light), read(dark), `${name} does not follow the theme`);
  }
});

/* Three of the five views assemble their own option and never call anything
 * here, so a colour this file sets reaches two charts out of five. That is why
 * the chrome is a theme: ECharts applies it under every option, including the
 * ones written somewhere else. A chart that said its own colours would be back
 * to ECharts' defaults in the places it forgot, which are drawn for a white
 * page and are what made the dark one look broken. */
test("the option carries the chart's shape, and none of its colours", () => {
  const option = inMode("light", () => optionBase(PAYLOAD));
  const written = JSON.stringify([option.xAxis, option.yAxis, option.dataZoom]);
  assert.doesNotMatch(written, /light:/, "a colour was written into the option");
  assert.equal(option.xAxis.type, "category");
  assert.equal(option.title, undefined, "a title under the panel's own heading");
  assert.equal(option.dataZoom[1].type, "slider");
});

/* The explorer has a slider as well, so the wheel was never the only way to
 * zoom here -- but a reader scrolling past a chart does not know which page
 * of the site they are on, and the dashboard and the explorer answering the
 * wheel differently would be worse than either answer. */
test("the explorer holds the wheel to the same key the dashboard does", () => {
  const option = optionBase(PAYLOAD);
  const inside = option.dataZoom.find((one) => one.type === "inside");
  assert.ok(inside, "the explorer zooms inside the plot as well as by slider");
  assert.equal(inside.zoomOnMouseWheel, ZOOM_KEY);
  assert.equal(inside.filterMode, "filter", "unchanged by naming the key");
});

test("every axis a chart here can use is themed, not just the ones in use", () => {
  // A series on a log scale or a time axis reads a different section of the
  // theme, and an unthemed section is an ECharts default nobody chose.
  const theme = inMode("light", () => pulseTheme());
  for (const axis of ["categoryAxis", "valueAxis", "timeAxis", "logAxis"]) {
    assert.equal(theme[axis].axisLabel.color, "light:var(--muted)", axis);
    assert.equal(theme[axis].splitArea.show, false, `${axis} bands the plot`);
  }
  // At 400px a grid measured in pixels from the edge cuts "140,000" in half.
  assert.equal(theme.grid.containLabel, true, "the labels have no room of their own");
});

test("the tooltip is the site's, with the explorer's own pointer", () => {
  // Reading a value off a series is what this page is for, so the pointer
  // crosses both axes. Everything else about the tooltip comes from the shared
  // frame, so it cannot drift from the tooltip on the dashboard.
  const option = inMode("light", () => optionBase(PAYLOAD));
  assert.equal(option.tooltip.axisPointer.type, "cross");
  assert.equal(option.tooltip.backgroundColor, "light:var(--panel)");
  assert.equal(option.tooltip.borderColor, "light:var(--line)");
  assert.equal(option.animation, false);
});

/* The period, going both ways. A link names days and a zoom is written in
 * percentages, so the two have to agree on the same grid: a day a link names
 * has to come back out of the zoom it produced, or the address bar would
 * rewrite itself the moment the page settled. */

const RUN = {
  dates: Array.from({ length: 11 }, (unused, index) => `2024-01-${String(index + 1).padStart(2, "0")}`),
  series: { close: Array.from({ length: 11 }, (unused, index) => index + 1) },
};

test("with no period named, the window is the extent of what is picked", () => {
  const late = { dates: RUN.dates, series: { late: [...Array(5).fill(null), 1, 2, 3, 4, 5, 6] } };
  assert.deepEqual(windowFor(late, ["late"], {}), { start: 50, end: 100 });
});

test("a named period is the period, and an unnamed end is the end of the axis", () => {
  // Not the end of the data: a reader who asked for everything after a day
  // asked for everything after it, and the extent is only what happens when
  // nothing at all was asked for. So the series here stops short of both ends
  // of the axis, which is what tells the two answers apart.
  const middle = {
    dates: RUN.dates,
    series: { middle: [null, null, 1, 2, 3, 4, 5, null, null, null, null] },
  };
  assert.deepEqual(windowFor(middle, ["middle"], {}), { start: 20, end: 60 });
  assert.deepEqual(windowFor(middle, ["middle"], { from: "2024-01-03" }), { start: 20, end: 100 });
  assert.deepEqual(windowFor(middle, ["middle"], { to: "2024-01-03" }), { start: 0, end: 20 });
});

test("a day a link names comes back out of the window it produced", () => {
  for (const period of [
    { from: "2024-01-01", to: "2024-01-11" },
    { from: "2024-01-04", to: "2024-01-09" },
    { from: "2024-01-06", to: "2024-01-06" },
  ]) {
    assert.deepEqual(daysIn(RUN, windowFor(RUN, ["close"], period)), period);
  }
});

test("a period reaching past the days there are stops at the days there are", () => {
  const window = windowFor(RUN, ["close"], { from: "2020-01-01", to: "2030-01-01" });
  assert.deepEqual(window, { start: 0, end: 100 });
  assert.deepEqual(daysIn(RUN, window), { from: "2024-01-01", to: "2024-01-11" });
});

test("a period falling inside a gap in the days becomes the gap", () => {
  // Snapping outwards crosses the two ends over, and an inverted window is one
  // echarts reads as the whole axis -- which is the one thing the reader did
  // not ask for.
  const split = { dates: ["2024-01-01", "2024-01-02", "2024-03-01"], series: { close: [1, 2, 3] } };
  const window = windowFor(split, ["close"], { from: "2024-01-10", to: "2024-02-10" });
  assert.deepEqual(window, { start: 50, end: 100 });
});

test("a window between two days is reported as the nearer of them", () => {
  // The axis has no half days on it, so a dragged zoom is written down as the
  // days it actually covers.
  assert.deepEqual(daysIn(RUN, { start: 29, end: 31 }), { from: "2024-01-04", to: "2024-01-04" });
  assert.deepEqual(daysIn(RUN, { start: 36, end: 100 }), { from: "2024-01-05", to: "2024-01-11" });
});

test("a window nothing has said anything about is the whole axis", () => {
  assert.deepEqual(daysIn(RUN, {}), { from: "2024-01-01", to: "2024-01-11" });
});

/* The scale. On the dashboard it is an instruction: three charts of prices and
 * counts, all of them positive, and log or linear is a reader's choice. Here
 * it is a preference, because a log axis has no zero and most of this table
 * reaches one. */

const SIGNED = {
  dates: ["2024-01-01", "2024-01-02", "2024-01-03"],
  series: {
    open: [10, 11, 12],
    high: [12, 13, 14],
    low: [9, 10, 11],
    close: [11, 12, 13],
    ONCHAIN_VOL_Z: [0.5, -0.2, 1.1],
    empty_band: [4, 0, 2],
  },
  units: {
    open: "usdt", high: "usdt", low: "usdt", close: "usdt",
    ONCHAIN_VOL_Z: "sd",
    empty_band: "transactions",
  },
};

test("a series that stays above zero may be drawn on a log axis", () => {
  assert.deepEqual(scaleFor(SIGNED, ["close"], "log"), { scale: "log", blocked: [], gaps: [] });
});

test("a series that reaches zero or below cannot, and says which it was", () => {
  assert.deepEqual(scaleFor(SIGNED, ["close", "ONCHAIN_VOL_Z"], "log"),
    { scale: "linear", blocked: ["ONCHAIN_VOL_Z"], gaps: [] });
});

const RUNS = {
  dates: SIGNED.dates,
  series: { count: [4, 0, 2], run: [1, 0, 3], less: [4, -1, 2], unsaid: [1, 0, 2] },
  units: { count: "transactions", run: "days", less: "transactions" },
};

test("a count at zero is a gap on a log axis, and is named", () => {
  assert.deepEqual(scaleFor(RUNS, ["count"], "log"), { scale: "log", blocked: [], gaps: ["count"] });
  for (const build of [(name) => overlayOption([name], RUNS, { scale: "log" }),
    (name) => singleSeriesOption(name, RUNS, { scale: "log" })]) {
    const option = build("count");
    assert.equal([option.yAxis].flat()[0].type, "log");
    assert.deepEqual(seriesNamed(option, "count").data, [4, null, 2]);
  }
  // On a linear axis there is room for it, so it is drawn.
  assert.deepEqual(seriesNamed(overlayOption(["count"], RUNS), "count").data, [4, 0, 2]);
});

test("zero that is a measurement, a negative or an unknown unit keeps it linear", () => {
  for (const name of ["run", "less", "unsaid"]) {
    assert.deepEqual(scaleFor(RUNS, [name], "log"), { scale: "linear", blocked: [name], gaps: [] });
  }
  // And one of those on the axis keeps the count's zeros drawn beside it.
  const { scale, gaps } = scaleFor(RUNS, ["count", "run"], "log");
  assert.deepEqual({ scale, gaps }, { scale: "linear", gaps: [] });
});

test("asking for linear asks nothing of the data", () => {
  assert.deepEqual(scaleFor(SIGNED, ["ONCHAIN_VOL_Z"], "linear"), { scale: "linear", blocked: [], gaps: [] });
});

test("the candlestick is read as the four series it is drawn from", () => {
  const withZero = { ...SIGNED, series: { ...SIGNED.series, low: [0, 10, 11] } };
  assert.deepEqual(scaleFor(withZero, [CANDLESTICK_LABEL], "log"), { scale: "linear", blocked: ["low"], gaps: [] });
});

test("the two sides of a chart take their own scales", () => {
  // Otherwise one signed series drawn against the right-hand edge drags the
  // price onto a linear axis it had no reason to be on.
  const axes = axesFor([CANDLESTICK_LABEL, "ONCHAIN_VOL_Z"], SIGNED, "log");
  assert.equal(axes.left.scale, "log");
  assert.equal(axes.right.scale, "linear");
  assert.deepEqual(axes.right.blocked, ["ONCHAIN_VOL_Z"]);

  const option = overlayOption([CANDLESTICK_LABEL, "ONCHAIN_VOL_Z"], SIGNED, { scale: "log" });
  assert.equal(option.yAxis[0].type, "log");
  assert.equal(option.yAxis[1].type, "value");
});

test("one axis is one scale, and a line beside a price shares it", () => {
  // Nothing splits until something that is not a price joins the candles.
  const axes = axesFor([CANDLESTICK_LABEL, "close"], SIGNED, "log");
  assert.equal(axes.right, null);
  assert.equal(overlayOption([CANDLESTICK_LABEL, "close"], SIGNED, { scale: "log" }).yAxis.type, "log");
});

test("every chart here is fitted to its data, lines as well as candles", () => {
  // A log axis left alone rounds out to whole powers of ten. The dashboard
  // fits only its candles, a line being a shape either way -- which holds for
  // one line spanning decades and not for five moving averages of one price,
  // which sat in the top fifth of the panel.
  for (const name of [CANDLESTICK_LABEL, "ONCHAIN_VOL_Z"]) {
    const option = singleSeriesOption(name, SIGNED, { scale: "log" });
    assert.equal(typeof option.yAxis.min, "function", name);
    assert.equal(typeof option.yAxis.max, "function", name);
  }
  // Fitted to what is on screen, so it follows the zoom: echarts hands these
  // the extent of the data still visible.
  const { min, max } = singleSeriesOption("close", SIGNED, { scale: "linear" }).yAxis;
  assert.equal(min({ min: 0, max: 100 }), -6);
  assert.equal(max({ min: 0, max: 100 }), 106);
});

test("no mark on this page carries a colour of its own", () => {
  // Red and green are the convention and are not available: there is no red
  // and no green among the tokens, and a chart may not invent a colour.
  const option = inMode("dark", () => overlayOption([CANDLESTICK_LABEL], SIGNED, { swings: SWINGS }));
  const colours = JSON.stringify(option.series);
  assert.equal(/#[0-9a-f]{3,6}/i.test(colours), false, colours);
  const [candles] = option.series;
  assert.equal(candles.itemStyle.color, "dark:var(--panel)", "an up day is hollow");
  assert.equal(candles.itemStyle.color0, "dark:var(--accent)", "a down day is filled");
  assert.equal(candles.itemStyle.borderColor, "dark:var(--accent)", "both are outlined in it");
});

test("the legend's mark for a swing is the colour the swing is drawn in", () => {
  // The legend takes its mark from the item style and not the line style, so
  // a series that sets only the line comes out in echarts' own palette.
  const option = inMode("light", () => overlayOption([CANDLESTICK_LABEL], SIGNED, { swings: SWINGS }));
  for (const series of option.series.filter((one) => one.name.startsWith("Swings"))) {
    assert.equal(series.itemStyle.color, series.lineStyle.color);
  }
});

test("the value axis shortens its numbers, on both sides of a chart", () => {
  // A log axis fitted to its data lands on numbers like 91478.43, and two of
  // those either side of a plot are a wall rather than a scale.
  const option = overlayOption([CANDLESTICK_LABEL, "ONCHAIN_VOL_Z"], SIGNED, { scale: "log" });
  assert.equal(option.yAxis[0].axisLabel.formatter(91478.43), "91.5k");
  assert.equal(option.yAxis[1].axisLabel.formatter(-1250), "-1.3k");
});

test("the lines are coloured from the ramp, and never from echarts' palette", () => {
  // The one rule the design skill does not bend: a colour comes from the
  // tokens. A line that sets none is drawn in the library's own blue, green
  // and orange, which is a palette nobody here chose.
  const built = [
    inMode("light", () => overlayOption(["close", "ONCHAIN_VOL_Z"], SIGNED, {})),
    // The stacked layout builds one chart per series through its own function,
    // which is a second place to forget.
    inMode("light", () => singleSeriesOption("close", SIGNED, {})),
  ];
  for (const option of built) {
    for (const series of option.series) {
      assert.ok(series.lineStyle.color, `${series.name} has no colour`);
      assert.equal(series.itemStyle.color, series.lineStyle.color, `${series.name}'s legend mark`);
    }
  }
});

/* The ramp has to interpolate for real here, so these two tokens answer with
 * colours rather than with their own names. The light end of the ramp and the
 * dark end of it, as the tokens hold them. */
const RAMP = { "--ramp-lo": "rgb(196, 211, 223)", "--ramp-hi": "rgb(34, 57, 77)" };

function onRamp(build) {
  const before = globalThis.getComputedStyle;
  globalThis.getComputedStyle = (node) => {
    const wanted = (node.style?.color ?? "").replace(/^var\(|\)$/g, "");
    return { color: RAMP[wanted] ?? "rgb(0, 0, 0)", fontFamily: "Manrope" };
  };
  try {
    return build();
  } finally {
    globalThis.getComputedStyle = before;
  }
}

/** How far along the ramp a colour sits, 0 at the light end and 1 at the dark. */
function along(colour) {
  const read = (text) => text.match(/\d+/g).map(Number);
  const [lo, hi, here] = [RAMP["--ramp-lo"], RAMP["--ramp-hi"], colour].map(read);
  return (here[0] - lo[0]) / (hi[0] - lo[0]);
}

test("a line never starts at the light end of the ramp, however many there are", () => {
  // That end is the ground: it is what the dashboard shades the day in
  // progress in, and a line drawn in it is invisible against a white panel.
  // A floor rather than a skipped step, because with twenty series a skipped
  // step is back where it started.
  for (const count of [1, 2, 5, 20]) {
    const colours = onRamp(() => lineColours(count));
    assert.equal(colours.length, count);
    assert.equal(new Set(colours).size, count, `${count} are not all distinct`);
    assert.ok(along(colours[0]) >= 0.3, `${count} lines start at ${along(colours[0])}`);
    assert.ok(along(colours[count - 1]) > 0.99, "and the last reaches the dark end");
  }
});

test("the value bands still take the whole ramp, including its light end", () => {
  // Their lightest is the smallest band, which is nearly always the one at the
  // top of the chart; the floor is for lines drawn over a panel.
  const bands = onRamp(() => ramp(8));
  assert.ok(along(bands[0]) < 0.01, `the bands start at ${along(bands[0])}`);
});

test("no chart carries echarts' own toolbar", () => {
  // Box zoom, reset and save as image, in the top left of every chart. Nobody
  // reached for them: the zoom a reader uses is the slider under the plot and
  // the wheel over it, and the toolbar had already cost a fix of its own for
  // sitting on top of that slider.
  const option = optionBase(PAYLOAD);
  assert.equal(option.toolbox, undefined);
  assert.equal(pulseTheme().toolbox, undefined, "and the theme stops dressing one");
  // The legend takes the room back.
  assert.equal(option.legend.left, 8);
});

test("the axis labels claim their own room instead of being given it twice", () => {
  // containLabel means these are the room outside the labels, not the room the
  // labels are drawn in. 56 on the left reserved 56 empty pixels and then let
  // the label take its width on top, so the plot began 93px in while the
  // panel's heading began at nothing.
  assert.equal(optionBase(PAYLOAD).grid.left, 8);
});

test("a wide chart leaves room after its last day, and a narrow one does not", () => {
  // The last day of a series is the one a reader came for and it was drawn
  // against the edge of the panel. The forty-eight pixels that fixes at 1280
  // are an eighth of the whole plot at 400, which costs more than it buys.
  assert.equal(optionBase(PAYLOAD, { narrow: false }).grid.right, 48);
  // Narrow keeps what it had: sixteen clipped the last date label, which is
  // centred on its tick and hangs half its width past it.
  assert.equal(optionBase(PAYLOAD, { narrow: true }).grid.right, 28);
  // And it reaches the charts through the builders the page actually calls.
  assert.equal(overlayOption(["close"], SIGNED, { narrow: true }).grid.right, 28);
  assert.equal(singleSeriesOption("close", SIGNED, { narrow: true }).grid.right, 28);
});

// ------------------------------------------------------- the unit in a tooltip

const UNIT_PAYLOAD = {
  dates: ["2024-01-01", "2024-01-02"],
  series: { close: [40000, 41000], volume: [795.15, 1199.9], ER_20: [0.83, 0.71] },
  units: { close: "usdt", volume: "btc", ER_20: "share" },
};

test("a tooltip row says what its number is in", () => {
  const html = seriesTooltip([
    { axisValueLabel: "2024-01-02", seriesName: "close", value: 41000 },
    { axisValueLabel: "2024-01-02", seriesName: "volume", value: 1199.9 },
  ], UNIT_PAYLOAD.units);
  assert.match(html, /^2024-01-02/);
  assert.match(html, /close: <strong>41,000 USDT<\/strong>/);
  assert.match(html, /volume: <strong>1,199\.9 BTC<\/strong>/);
});

test("a series that is in nothing gets no invented unit", () => {
  const html = seriesTooltip(
    [{ axisValueLabel: "2024-01-02", seriesName: "ER_20", value: 0.83 }],
    UNIT_PAYLOAD.units,
  );
  assert.match(html, /ER_20: <strong>0\.83<\/strong>/);
  assert.doesNotMatch(html, /share|ratio/);
});

test("a missing day is said rather than drawn as a number", () => {
  const html = seriesTooltip(
    [{ axisValueLabel: "2024-01-02", seriesName: "close", value: null }],
    UNIT_PAYLOAD.units,
  );
  assert.match(html, /close: <strong>none<\/strong>/);
  assert.doesNotMatch(html, /USDT/);
});

test("a candlestick spells out its four numbers, each in the same unit", () => {
  const html = seriesTooltip([{
    axisValueLabel: "2024-01-02",
    seriesName: "Candles",
    seriesType: "candlestick",
    data: [1, 40000, 41000, 39500, 41500],
  }], { Candles: "usdt" });
  for (const word of ["open", "high", "low", "close"]) assert.match(html, new RegExp(word));
  assert.equal(html.match(/USDT/g).length, 4, "a candle has four numbers and four units");
});

test("the candlestick borrows the unit of the close it is drawn from", () => {
  const units = unitsFor(UNIT_PAYLOAD);
  assert.equal(units[CANDLESTICK_LABEL], "usdt");
  assert.equal(unitSuffix(CANDLESTICK_LABEL, units), "USDT");
  // Everything else is left exactly as the table had it.
  assert.equal(units.volume, "btc");

  // A payload with no close has nothing to borrow, and says nothing rather
  // than guessing.
  assert.equal(unitsFor({ units: { volume: "btc" } })[CANDLESTICK_LABEL], undefined);
  assert.deepEqual(unitsFor({}), {});
  assert.deepEqual(unitsFor(null), {});

  // Through a built option, which is the path the page actually takes: the
  // chart carries the table, and the table is where the candlestick's name is
  // the one thing missing.
  const html = optionBase(UNIT_PAYLOAD, {}).tooltip.formatter([{
    axisValueLabel: "2024-01-02",
    seriesName: CANDLESTICK_LABEL,
    seriesType: "candlestick",
    data: [1, 40000, 41000, 39500, 41500],
  }]);
  assert.equal(html.match(/USDT/g).length, 4, "a candle has four numbers and four units");
});

test("the explorer's charts are built with that tooltip", () => {
  // The option carries it, rather than a page remembering to pass one: any
  // series can be drawn beside any other here, so two rows of one tooltip are
  // routinely in different things.
  const option = overlayOption(["close", "volume"], UNIT_PAYLOAD, {});
  assert.equal(typeof option.tooltip.formatter, "function");
  const html = option.tooltip.formatter([
    { axisValueLabel: "2024-01-02", seriesName: "close", value: 41000 },
  ]);
  assert.match(html, /41,000 USDT/);
});

const ZERO = [{ yAxis: 0 }];
const ACROSS_ZERO = {
  dates: ["2024-01-01", "2024-01-02", "2024-01-03"],
  series: {
    close: [11, 12, 13], up: [0, null, 2], z: [0.5, -0.2, 1.1], y: [-1, null, 1], r: [-3, 2, 4],
  },
  units: { close: "usdt", up: "sd", z: "sd", y: "sd", r: "change" },
};
const zeros = (option) => option.series.filter((one) => one.markLine).map((one) => one.name);

test("zero is drawn for a line that goes either side of it, and for no other", () => {
  const option = overlayOption(["close", "z"], ACROSS_ZERO);
  assert.deepEqual(zeros(option), ["z"]);
  assert.deepEqual(seriesNamed(option, "z").markLine.data, ZERO);
  assert.deepEqual(zeros(overlayOption(["close", "up"], ACROSS_ZERO)), []);
});

test("every line that goes either side of zero carries it, so hiding one keeps it", () => {
  assert.deepEqual(zeros(overlayOption(["close", "z", "y"], ACROSS_ZERO)), ["z", "y"]);
});

test("two axes with a zero each draw neither, and stacked each has its own", () => {
  assert.deepEqual(zeros(overlayOption(["z", "r"], ACROSS_ZERO)), []);
  assert.deepEqual(zeros(singleSeriesOption("z", ACROSS_ZERO)), ["z"]);
  assert.deepEqual(zeros(singleSeriesOption("r", ACROSS_ZERO)), ["r"]);
  assert.deepEqual(zeros(singleSeriesOption("close", ACROSS_ZERO)), []);
});
