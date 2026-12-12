import { test } from "node:test";
import assert from "node:assert/strict";

import {
  DataError,
  parseCsvLine,
  parseFeatureCsv,
  parseSwingsCsv,
  readAmounts,
  readPrice,
  readTxSize,
} from "../data.js";

test("a quoted field keeps its comma", () => {
  assert.deepEqual(parseCsvLine('a,"b,c",d'), ["a", "b,c", "d"]);
});

test("a doubled quote inside a quoted field is one quote", () => {
  assert.deepEqual(parseCsvLine('a,"he said ""hi""",b'), ["a", 'he said "hi"', "b"]);
});

test("an empty trailing field is still a field", () => {
  assert.deepEqual(parseCsvLine("a,b,"), ["a", "b", ""]);
});

const FEATURES = ["date,close,vol", "2024-01-01,100,1.5", "2024-01-02,101,", "2024-01-03,,2.5"].join(
  "\n",
);

test("a feature file becomes dates and series", () => {
  const { dates, series } = parseFeatureCsv(FEATURES, "f.csv");
  assert.deepEqual(dates, ["2024-01-01", "2024-01-02", "2024-01-03"]);
  assert.deepEqual(series.close, [100, 101, null]);
  assert.deepEqual(series.vol, [1.5, null, 2.5]);
});

test("a blank, a dash and a NaN all read as a gap, not as zero", () => {
  // A zero would be plotted as a real value sitting on the axis, which reads as
  // a measurement rather than as missing data.
  const { series } = parseFeatureCsv("date,x\n2024-01-01,\n2024-01-02,-\n2024-01-03,NaN", "f.csv");
  assert.deepEqual(series.x, [null, null, null]);
});

test("a file whose first column is not date is refused", () => {
  assert.throws(() => parseFeatureCsv("day,x\n2024-01-01,1", "f.csv"), {
    name: "DataError",
    message: /first column must be "date"/,
  });
});

test("a repeated column name is refused rather than silently kept once", () => {
  assert.throws(() => parseFeatureCsv("date,x,x\n2024-01-01,1,2", "f.csv"), {
    message: /"x" appears twice/,
  });
});

test("a row whose date is not a day is refused, with the line number", () => {
  assert.throws(() => parseFeatureCsv("date,x\n2024-01-01,1\nlater,2", "f.csv"), {
    message: /line 3: "later"/,
  });
});

test("a header with no rows under it is refused", () => {
  assert.throws(() => parseFeatureCsv("date,x\n", "f.csv"), { message: /no rows/ });
});

test("a timestamp is cut back to its day", () => {
  const { dates } = parseFeatureCsv("date,x\n2024-01-01 00:00:00,1", "f.csv");
  assert.deepEqual(dates, ["2024-01-01"]);
});

test("price records become ordered OHLC rows", () => {
  const rows = readPrice([
    { timestamp: "2024-01-01", open: 1, high: 3, low: 0.5, close: 2, volume: 10 },
  ]);
  assert.deepEqual(rows, [
    { date: "2024-01-01", open: 1, high: 3, low: 0.5, close: 2, volume: 10 },
  ]);
});

test("a price record missing a close is refused and names the day", () => {
  assert.throws(() => readPrice([{ timestamp: "2024-01-01", open: 1, high: 3, low: 1 }]), {
    message: /2024-01-01: close is not a number/,
  });
});

test("amounts come back sorted by day whatever order the object was in", () => {
  const rows = readAmounts({ "2024-01-03": 3, "2024-01-01": 1, "2024-01-02": 2 });
  assert.deepEqual(
    rows.map((row) => row.date),
    ["2024-01-01", "2024-01-02", "2024-01-03"],
  );
});

test("an amounts payload that is an array is refused", () => {
  assert.throws(() => readAmounts([["2024-01-01", 1]]), { message: /mapping day to total/ });
});

test("the band file gives its labels and one row per day", () => {
  const { labels, rows } = readTxSize([
    ["date", "0-0.001", "1000+"],
    ["2024-01-01", 5, 1],
  ]);
  assert.deepEqual(labels, ["0-0.001", "1000+"]);
  assert.deepEqual(rows, [{ date: "2024-01-01", counts: [5, 1] }]);
});

test("a band row of the wrong width is refused, with both widths", () => {
  assert.throws(
    () =>
      readTxSize([
        ["date", "a", "b"],
        ["2024-01-01", 5],
      ]),
    { message: /expected 3 values, got 2/ },
  );
});

test("swings keep their dates as text and their numbers as numbers", () => {
  const swings = parseSwingsCsv(
    "start_date,end_date,direction,amplitude\n2024-01-01,2024-01-05,up,0.12",
  );
  assert.equal(swings[0].start_date, "2024-01-01");
  assert.equal(swings[0].direction, "up");
  assert.equal(swings[0].amplitude, 0.12);
});

test("a swings file without a direction column is refused", () => {
  assert.throws(() => parseSwingsCsv("start_date,end_date\n2024-01-01,2024-01-05"), {
    message: /no "direction" column/,
  });
});

test("DataError is what every refusal above throws", () => {
  assert.throws(() => parseFeatureCsv("nope", "f.csv"), DataError);
});
