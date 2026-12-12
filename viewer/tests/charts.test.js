import { test } from "node:test";
import assert from "node:assert/strict";

import {
  CANDLESTICK_LABEL,
  candlestickSeries,
  hasCandlestick,
  numbers,
  overlayOption,
  singleSeriesOption,
  swingSeries,
} from "../charts.js";
import { movingAverage } from "../views/price.js";
import { merge } from "../views/raw.js";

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
  const option = singleSeriesOption("close", PAYLOAD);
  assert.equal(option.legend.show, false);
  assert.equal(option.series.length, 1);
  assert.equal(option.title.text, "close");
});

test("a moving average is empty until its window is full", () => {
  const average = movingAverage([1, 2, 3, 4], 3);
  assert.deepEqual(average, [null, null, 2, 3]);
});

test("the running sum gives the same answer as summing each window", () => {
  // The running sum is an optimisation; this is what it has to agree with.
  const values = Array.from({ length: 200 }, (_, index) => Math.sin(index) * 1000 + index);
  const window = 20;
  const got = movingAverage(values, window);
  for (let index = window - 1; index < values.length; index += 1) {
    const slice = values.slice(index - window + 1, index + 1);
    const expected = slice.reduce((total, value) => total + value, 0) / window;
    assert.ok(Math.abs(got[index] - expected) < 1e-9, `differs at ${index}`);
  }
});

test("the raw views join the two files on the union of their days", () => {
  const merged = merge(
    [
      { date: "2024-01-01", amount: 5 },
      { date: "2024-01-02", amount: 6 },
    ],
    { labels: ["band"], rows: [{ date: "2024-01-02", counts: [7] }] },
  );
  assert.deepEqual(merged.dates, ["2024-01-01", "2024-01-02"]);
  // The day the band file lacks is a gap there, and does not shift the amounts.
  assert.deepEqual(merged.series.band, [null, 7]);
  assert.deepEqual(merged.series.daily_amount, [5, 6]);
});
