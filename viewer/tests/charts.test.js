import { test } from "node:test";
import assert from "node:assert/strict";

import {
  CANDLESTICK_LABEL,
  candlestickSeries,
  daysIn,
  hasCandlestick,
  numbers,
  optionBase,
  overlayOption,
  pulseTheme,
  singleSeriesOption,
  swingSeries,
  windowFor,
} from "../charts.js";

const PAYLOAD = {
  dates: ["2024-01-01", "2024-01-02", "2024-01-03"],
  series: {
    open: [10, 11, 12],
    high: [12, 13, 14],
    low: [9, 10, 11],
    close: [11, 12, 13],
    ONCHAIN_VOL_Z: [0.5, -0.2, 1.1],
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

test("without the candlestick there is one axis however many series are picked", () => {
  const option = overlayOption(["close", "ONCHAIN_VOL_Z"], PAYLOAD);
  assert.ok(!Array.isArray(option.yAxis));
  assert.equal(option.series.length, 2);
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
    ["the toolbox", (theme) => theme.toolbox.iconStyle.borderColor],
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
  const written = JSON.stringify([option.xAxis, option.yAxis, option.dataZoom, option.toolbox]);
  assert.doesNotMatch(written, /light:/, "a colour was written into the option");
  assert.equal(option.xAxis.type, "category");
  assert.equal(option.title, undefined, "a title under the panel's own heading");
  assert.equal(option.dataZoom[1].type, "slider");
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
