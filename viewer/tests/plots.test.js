import test from "node:test";
import assert from "node:assert/strict";

import {
  bandsChart, candleChart, compact, echartsReady, fitted, insideZoom, lineChart, logBaseFor, precise,
} from "../plots.js";
import { agreementChart, callsChart, gainsChart, neededChart, triesChart, weekdaysChart } from "../result-plots.js";

test("an axis label is short enough to be one", () => {
  assert.equal(compact(0.5), "0.5");
  assert.equal(compact(999), "999");
  assert.equal(compact(1234), "1.2k");
  assert.equal(compact(45_600_000), "45.6M");
  assert.equal(compact(2_300_000_000), "2.3B");
  // Shortened by magnitude and given its sign back. The dashboard draws
  // prices and counts and never asked; the explorer draws returns and
  // z-scores, and a negative that skipped the shortening printed in full
  // beside its shortened neighbours.
  assert.equal(compact(-1234), "-1.2k");
  assert.equal(compact(-45_600_000), "-45.6M");
  assert.equal(compact(-0.5), "-0.5");
  // Something small is not nothing.
  assert.equal(compact(0.00123), "0.0012");
  assert.equal(compact(-0.0004), "-0.0004");
  assert.equal(compact(0.000000032), "3.2e-8");
  assert.equal(compact(0), "0");
});

test("the chart library already on the page is not fetched again", async () => {
  // The dashboard loads it with a script tag, because every one of its charts
  // is a chart.
  const asked = [];
  globalThis.echarts = { init: () => {} };
  globalThis.document = { createElement: () => { asked.push("made"); return {}; } };
  assert.equal(await echartsReady(), globalThis.echarts);
  assert.deepEqual(asked, []);
});

test("and is fetched once when it is not", async () => {
  delete globalThis.echarts;
  const tags = [];
  globalThis.document = {
    createElement: () => {
      const tag = { listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; } };
      tags.push(tag);
      return tag;
    },
    body: { appendChild() {} },
  };
  const ready = echartsReady("lib/echarts.min.js");
  assert.equal(tags.length, 1);
  assert.equal(tags[0].src, "lib/echarts.min.js");
  globalThis.echarts = { init: () => {} };
  tags[0].listeners.load();
  assert.equal(await ready, globalThis.echarts);
});

test("a library that will not load is a failure the page can report", async () => {
  delete globalThis.echarts;
  const tags = [];
  globalThis.document = {
    createElement: () => {
      const tag = { listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; } };
      tags.push(tag);
      return tag;
    },
    body: { appendChild() {} },
  };
  const ready = echartsReady("lib/nothing.js");
  tags[0].listeners.error();
  await assert.rejects(ready, /lib\/nothing.js could not be loaded/);
});

// ---- candles ---------------------------------------------------------------

/** Enough of a page for the token probe; each token answers for itself. */
function withTokens(run) {
  globalThis.document = {
    createElement: () => ({ style: {} }),
    body: { style: {}, appendChild() {} },
  };
  globalThis.getComputedStyle = (node) => ({
    color: node.style?.color ?? "", fontFamily: "Manrope",
  });
  return run();
}

const VIEW = { from: 0, to: 1000, width: 900 };
const CANDLES = [[0, 10, 12, 9, 13], [86400000, 12, 11, 10, 14]];

test("a linear axis leaves room above the highest point and below the lowest", () => {
  const { min, max } = fitted("linear");
  const extent = { min: 100, max: 200 };
  assert.equal(min(extent), 94);
  assert.equal(max(extent), 206);
});

test("a log axis leaves the same room as a ratio, not as a distance", () => {
  const { min, max } = fitted("log");
  const extent = { min: 1000, max: 100000 };
  // Room is a proportion of the axis, and on a log axis the axis is a ratio:
  // the same 6% at both ends of two decades.
  assert.ok(min(extent) < 1000 && min(extent) > 700, min(extent));
  assert.ok(max(extent) > 100000 && max(extent) < 140000, max(extent));
  const span = Math.log10(max(extent) / min(extent));
  assert.ok(Math.abs(span - 2 * 1.12) < 0.01, `padded span ${span}`);
});

test("a log axis of bands takes steps of a hundred where ten powers of ten would lose its labels", () => {
  const base = (...counts) => logBaseFor([{ counts }]);
  assert.equal(base(2.099e-5, 7236833), 100);
  assert.equal(base(1, 12e6), 10);
  assert.equal(base(1, 1e9), 10);
  assert.equal(base(1, 1e10), 100);
  assert.equal(logBaseFor([{ counts: [0, 2.099e-5] }, { counts: [7236833, 0] }]), 100, "over all the days");
  assert.equal(base(0, 5), 10, "a zero is not drawn");
  assert.equal(logBaseFor([]), 10);
  const { yAxis } = withTokens(() => bandsChart({
    labels: ["a", "b"], buckets: [{ date: "2010-09-28", counts: [2.099e-5, 7236833] }], view: VIEW }));
  assert.equal(yAxis.logBase, 100);
});

test("a log axis is not asked to show a zero it cannot", () => {
  const { min, max } = fitted("log");
  assert.equal(min({ min: 0, max: 50 }), 0, "left alone rather than divided by");
  assert.equal(max({ min: 0, max: 50 }), 50);
});

test("the price is drawn as candles, from the days given", () => {
  const option = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "log", unit: (v) => `$${v}`,
  }));
  assert.equal(option.series.length, 1);
  assert.equal(option.series[0].type, "candlestick");
  assert.deepEqual(option.series[0].data, CANDLES);
  assert.equal(option.animation, false);
});

/* An axis label and a tooltip are not the same job, and the difference is
 * room. `plots.js` draws into a fixed `grid.left` and sets no `containLabel`,
 * so a label wider than that margin is cut rather than accommodated -- and
 * cut from the left, labels being right-aligned to the axis. Putting the unit
 * on every label is what overflowed it: the live axis read "6.4k USDT" and
 * "9.7k USDT", the tails of "56.4k" and "39.7k", beside a card reading 47,078
 * USDT. A chart that contradicts the figure it exists to let a reader check is
 * worse than a chart with no labels at all. */
test("the price axis states the number, and the tooltip states the unit", () => {
  const option = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "log", unit: (v) => `${compact(v)} USDT`,
  }));

  const label = option.yAxis.axisLabel.formatter;
  assert.equal(label(56_400), "56.4k", "the axis carries the number alone");
  assert.equal(label(39_700), "39.7k");
  assert.ok(!label(56_400).includes("USDT"), "a unit on every label is what overflowed the grid");

  // Thrown away rather than moved would be the other way to fail this.
  const tooltip = option.tooltip.formatter([
    { seriesType: "candlestick", value: CANDLES[0] },
  ]);
  assert.ok(tooltip.includes("USDT"), "the tooltip is read one value at a time, and says which");
});

/* The sibling chart takes its axis format and its unit as two arguments, so
 * it can be given the same mistake by anybody wiring it up. */
test("a line chart's axis takes its format, never its unit", () => {
  const option = withTokens(() => lineChart({
    data: [[0, 1234]], colour: "var(--ink)", view: VIEW, scale: "log",
    format: compact,
    unit: (v) => `${compact(v)} BTC`,
  }));
  assert.equal(option.yAxis.axisLabel.formatter(1234), "1.2k");
  assert.ok(!option.yAxis.axisLabel.formatter(1234).includes("BTC"));
  assert.equal(option.tooltip.valueFormatter(1234), "1.2k BTC");
});

/* The bug this guards: ECharts' `inside` zoom takes a plain wheel and calls
 * preventDefault, so on a page of stacked charts a reader scrolling toward
 * the next panel re-periods the one under the pointer and the page stays put.
 * With a modifier named, ECharts leaves an unmodified wheel alone entirely.
 *
 * The three dashboard charts are joined by `echarts.connect`, so they have to
 * agree about this or a wheel will move one window and not the others. */
test("the wheel belongs to the page, and a held key zooms", () => {
  const view = VIEW;
  const built = withTokens(() => [
    candleChart({ data: CANDLES, view, scale: "log", unit: compact }),
    lineChart({ data: [[0, 1]], colour: "var(--ink)", view, scale: "log", format: compact, unit: compact }),
    bandsChart({ labels: ["a"], buckets: [{ at: 0, counts: [1] }], view, scale: "log" }),
  ]);

  for (const option of built) {
    const [inside] = option.dataZoom;
    assert.equal(inside.type, "inside");
    assert.equal(inside.zoomOnMouseWheel, "ctrl",
      "a plain wheel would scroll the chart and swallow the page's scroll");
  }

  const keys = new Set(built.map((option) => option.dataZoom[0].zoomOnMouseWheel));
  assert.equal(keys.size, 1, "charts joined by echarts.connect must agree about the wheel");

  // Naming the key must not quietly change what the zoom does to the data.
  // 'filter' drops the points outside the window, which is what lets a log
  // axis rescale to the period; the bands are bucketed to the window already
  // and filtering them again is what that chart is built to avoid.
  const [candles, line, bands] = built.map((option) => option.dataZoom[0].filterMode);
  assert.equal(candles, "filter");
  assert.equal(line, "filter");
  assert.equal(bands, "none", "the bands are bucketed to the window, not filtered to it");
});

/* A figure in an article passes `zoom: false` and is not navigable at all --
 * a decision of 2026-12-20, its caption asserting a span. The key must not
 * quietly hand it back. */
test("a chart that does not zoom is given no zoom to hold a key over", () => {
  const view = VIEW;
  const built = withTokens(() => [
    candleChart({ data: CANDLES, view, scale: "log", unit: compact, zoom: false }),
    lineChart({
      data: [[0, 1]], colour: "var(--ink)", view, scale: "log",
      format: compact, unit: compact, zoom: false,
    }),
    bandsChart({ labels: ["a"], buckets: [{ at: 0, counts: [1] }], view, scale: "log", zoom: false }),
  ]);
  for (const option of built) assert.deepEqual(option.dataZoom, []);
});

test("the filter mode is still the builder's own", () => {
  // 'filter' lets a log axis rescale to the window; the bands are bucketed to
  // it already and must not be filtered again.
  assert.equal(insideZoom("filter")[0].filterMode, "filter");
  assert.equal(insideZoom("none")[0].filterMode, "none");
});

// Red and green are the convention and there are no such tokens. A difference
// carried by fill survives being colourblind, and being printed.
test("an up day differs from a down day by fill and not by colour", () => {
  const { itemStyle } = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "log", unit: (v) => `$${v}`,
  })).series[0];
  assert.equal(itemStyle.borderColor, itemStyle.borderColor0, "outlined the same");
  assert.notEqual(itemStyle.color, itemStyle.color0, "and filled differently");
  assert.equal(itemStyle.color, "var(--panel)", "up is the panel showing through");
  assert.equal(itemStyle.color0, "var(--accent)");
});

test("the candles follow the scale the reader picked, and fit it", () => {
  const log = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "log", unit: (v) => `$${v}`,
  }));
  const linear = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "linear", unit: (v) => `$${v}`,
  }));
  assert.equal(log.yAxis.type, "log");
  assert.equal(linear.yAxis.type, "value");
  // Not left to round out to whole powers of ten, which is what put sixty
  // days of candles into a fifth of the panel.
  assert.equal(typeof log.yAxis.min, "function");
  assert.equal(typeof linear.yAxis.min, "function");
});

/**
 * A hovered point, as ECharts hands it to a formatter: `data` is the item the
 * series was given, and `value` is the numbers it was given as. They are the
 * same array for a plain point, which is why a fixture that carried only one
 * of them went on passing while the running day froze the live chart.
 */
const hovered = (item) => ({
  seriesType: "candlestick",
  data: item,
  value: Array.isArray(item) ? item : item.value,
});

function fourNumbers(said, [when, open, close, low, high]) {
  assert.match(said, new RegExp(new Date(when).toISOString().slice(0, 10)));
  for (const [name, value] of [["open", open], ["high", high], ["low", low], ["close", close]]) {
    assert.match(said, new RegExp(`${name} <strong>\\$${value}</strong>`), name);
  }
}

test("a candle's tooltip says all four of the numbers it is made of", () => {
  const option = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "log", unit: (v) => `$${v}`,
  }));
  fourNumbers(option.tooltip.formatter([hovered(CANDLES[0])]), CANDLES[0]);
});

// The day still running is the one point that is handed over wrapped, so that
// it can be outlined rather than filled.
test("the running day's candle carries its outline, and its numbers", () => {
  const option = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "log", unit: (v) => `$${v}`,
    running: CANDLES[1][0],
  }));
  const [finished, today] = option.series[0].data;
  assert.deepEqual(finished, CANDLES[0], "a finished day is the row itself");
  assert.deepEqual(today.value, CANDLES[1], "and the running day is that row, wrapped");
  assert.equal(today.itemStyle.borderType, "dashed");
});

// The bug of 2026-12-21: the tooltip read the item rather than its value, so
// hovering the one wrapped day threw, and a formatter that throws leaves the
// tooltip stuck on the last day it drew -- the whole chart reads as frozen.
test("and its tooltip answers, where reading the wrapped item threw", () => {
  const option = withTokens(() => candleChart({
    data: CANDLES, view: VIEW, scale: "log", unit: (v) => `$${v}`,
    running: CANDLES[1][0],
  }));
  const today = option.series[0].data[1];
  fourNumbers(option.tooltip.formatter([hovered(today)]), CANDLES[1]);
});

test("a tooltip number keeps the precision an axis label throws away", () => {
  // An axis is a wall of digits without compact; a tooltip appears because
  // somebody is reading one value off one day, and 41.5k is not that value.
  assert.equal(compact(41461.9), "41.5k");
  assert.equal(precise(41461.9), "41,461.9");

  // Across the range this page draws: a price, a count, a share, a return.
  assert.equal(precise(2299856.857), "2,299,856.9");
  assert.equal(precise(1199.888264), "1,199.8883");
  assert.equal(precise(0.8312), "0.8312");
  assert.equal(precise(0.0234), "0.0234");
  assert.equal(precise(-0.0234), "-0.0234");
  assert.equal(precise(0), "0");
});

/* The default source is the one thing here that cannot be passed in, so it is
 * the one that can be wrong without anybody noticing: a script tag's `src` is
 * relative to the document, and this used to default to a bare "lib/..." that
 * only resolved from a page inside `viewer/`. The 11.2a spike hit it from one
 * directory up, and an article's page is about to live in a folder of its own.
 */
test("the chart library is found from a page at any depth", async () => {
  delete globalThis.echarts;
  const tags = [];
  globalThis.document = {
    createElement: () => {
      const tag = { listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; } };
      tags.push(tag);
      return tag;
    },
    body: { appendChild() {} },
  };
  echartsReady();

  const src = tags[0].src;
  assert.ok(!src.startsWith("lib/"), `${src} is relative to the page, so it moves with the page`);
  assert.match(src, /^[a-z]+:\/\//, `${src} should be absolute`);
  assert.match(src, /\/viewer\/lib\/echarts\.min\.js$/, `${src} should name the vendored copy`);
});

test("the needed shares are marks beside a line at the share asked about", () => {
  const { series, xAxis } = withTokens(() => neededChart({
    groups: [["1 day", [50, 70]], ["28 days", [57, 77]]],
    kinds: ["on large", "on small"], asked: 70, least: 50,
  }));
  const [large, small] = series;
  assert.deepEqual(large.data.map((one) => one.value), [[50, "1 day"], [57, "28 days"]]);
  // A figure on the dashed line stands beside its mark, not under the line.
  assert.deepEqual(small.data.map((one) => one.label.position), ["right", "top"]);
  assert.deepEqual(large.markLine.data, [{ xAxis: 70 }]);
  assert.equal(small.markLine, undefined, "one line, not one for each kind");
  assert.notEqual(large.symbol, small.symbol);
  // The lowest share tried stands for everything below it.
  assert.equal(large.label.formatter({ value: [50] }), "\u226450%");
  assert.equal(large.label.formatter({ value: [57] }), "57%");
  assert.ok(xAxis.min < 50 && xAxis.max > 77);
});

test("the money by tries is on a log axis around the line where holding is", () => {
  const draw = (values) => withTokens(() => triesChart({ groups: [["1 try", values]], kinds: ["jumpy", "slow"] }));
  const { series, xAxis } = draw([0.135, 1.07]);
  assert.equal(xAxis.type, "log");
  assert.deepEqual([xAxis.min, xAxis.max], [0.1, 10]);
  assert.deepEqual(series[0].markLine.data, [{ xAxis: 1 }]);
  // Two marks of a row can be close, so their figures are on opposite sides, and
  // one near the dashed line keeps to its own side of it.
  assert.deepEqual(series.map((one) => one.data[0].label),
    [{ position: "bottom" }, { position: "top", align: "left" }]);
  assert.equal(draw([0.1, 0.77]).series[1].data[0].label.align, "right");
  assert.equal(series[0].label.formatter({ value: [0.135] }), "0.14\u00d7");
  assert.equal(series[0].label.formatter({ value: [4.81] }), "4.8\u00d7");
  // Nothing falls off either end.
  const far = draw([0.02, 30]).xAxis;
  assert.ok(far.min <= 0.02 && far.max >= 30);
});

test("the shares after each call are marks around a line at half", () => {
  const draw = (values) => withTokens(() => callsChart({ groups: [["Weekdays", values]], kinds: ["large", "small"] }));
  const { series, xAxis } = draw([60.4, 48.9]);
  assert.deepEqual(series[0].markLine.data, [{ xAxis: 50 }]);
  // A figure near the dashed line keeps to its own side of it.
  assert.deepEqual(series.map((one) => one.data[0].label),
    [{ position: "top" }, { position: "top", align: "right" }]);
  assert.equal(series[0].label.formatter({ value: [60.4] }), "60%");
  assert.ok(xAxis.min < 48.9 && xAxis.max > 60.4);
  // Nothing falls off either end, and a share has both ends.
  const far = draw([99, 1]).xAxis;
  assert.deepEqual([far.min, far.max], [0, 100]);
});

test("the weekdays of every measure are on one scale, with the weekend apart", () => {
  const { series, yAxis, grid } = withTokens(() => weekdaysChart({
    groups: [["Fee", [-6, 5, 12, 16, 21, -9, -29]], ["Price", [17, 9, 14, 12, 10, -34, -16]]],
  }));
  assert.equal(grid.length, 2);
  assert.deepEqual(yAxis.map(({ min, max }) => [min, max]), [[-40, 40], [-40, 40]]);
  const looks = series[0].data.map((day) => day.itemStyle.opacity);
  assert.equal(new Set(looks.slice(0, 5)).size, 1);
  assert.notEqual(looks[4], looks[5]);
  // A figure stands at the far end of its bar, whichever way that goes.
  assert.deepEqual(series[0].data.slice(0, 2).map((day) => day.label.position), ["bottom", "top"]);
});

test("the length in use is the dark bar, and on a phone the only one with a figure", () => {
  const draw = (width) => withTokens(() => agreementChart({
    lengths: [7, 21, 49], groups: [["Trading", [0.67, 0.6, 0.5], 21], ["Turning", [0.03, 0.1, -0.1], 49]], width,
  })).series;
  const [trading, turning] = draw(900);
  assert.deepEqual(trading.data.map((bar) => bar.itemStyle.opacity === 1), [false, true, false]);
  assert.deepEqual(turning.data.map((bar) => bar.itemStyle.opacity === 1), [false, false, true]);
  assert.ok(trading.data.every((bar) => bar.label.show));
  assert.deepEqual(draw(360)[0].data.map((bar) => bar.label.show), [false, true, false]);
  assert.equal(turning.label.formatter({ value: -0.1 }), "\u22120.10");
});

test("a gain is a mark on its range, with zero and the limit always in sight", () => {
  const { series, xAxis, legend } = withTokens(() => gainsChart({
    groups: [["All", [-0.021, -0.004, 0.003]], ["Fee", [-0.002, 0.001, 0.004]]], size: 0.01,
  }));
  assert.deepEqual([xAxis.min, xAxis.max], [-0.03, 0.01]);
  assert.deepEqual(series[0].data.map(({ value }) => value), [[-0.004, "All"], [0.001, "Fee"]]);
  const ranges = series.filter(({ name }) => name === "range");
  assert.deepEqual(ranges.map(({ data }) => data),
    [[[-0.021, "All"], [0.003, "All"]], [[-0.002, "Fee"], [0.004, "Fee"]]]);
  assert.deepEqual([series[0], ranges[0]].map(({ markLine }) => markLine.data), [[{ xAxis: 0.01 }], [{ xAxis: 0 }]]);
  assert.deepEqual(legend.data.map(({ name }) => name), ["gain", "range"]);
});
