import { test } from "node:test";
import assert from "node:assert/strict";

import { bandPoints, bandsTooltip } from "../bands.js";
import { bucketCounts } from "../buckets.js";

const LABELS = ["small", "large"];

const DAYS = [
  { date: "2019-06-28", counts: [30, 10] },
  { date: "2019-06-29", counts: [60, 20] },
  { date: "2019-06-30", counts: [90, 30] },
  { date: "2019-07-01", counts: [50, 50] },
  { date: "2019-07-02", counts: [70, 30] },
];

const at = (date) => new Date(`${date}T00:00:00Z`).getTime();

/** What ECharts hands a formatter for the point at this x, as a stack does. */
function hover(buckets, when) {
  const series = LABELS.map((label, index) => ({
    seriesName: label,
    data: bandPoints(buckets, index),
  }));
  const found = series.map((one) => ({
    seriesName: one.seriesName,
    value: one.data.find((point) => point[0] === when),
  }));
  return found.every((one) => one.value) ? found : [];
}

test("a point carries the time, the count and the days it covers", () => {
  const buckets = bucketCounts(DAYS, "day");
  const points = bandPoints(buckets, 1);
  assert.deepEqual(points[0], [at("2019-06-28"), 10, 1]);
  assert.deepEqual(points[3], [at("2019-07-01"), 50, 1]);
});

// A log axis has no zero, so a band that saw nothing is left blank rather than
// drawn on the axis, where it would be a line claiming a value it cannot have.
test("a band that saw nothing is blank on a log axis and zero on a linear one", () => {
  const buckets = [{ date: "2020-01-01", counts: [5, 0], days: 1 }];
  assert.equal(bandPoints(buckets, 1, { blankZero: true })[0][1], null);
  assert.equal(bandPoints(buckets, 1)[0][1], 0);
  // Only the value is blanked: the point still says when it was and how long.
  assert.deepEqual(bandPoints(buckets, 1, { blankZero: true })[0].slice(2), [1]);
});

test("a bucket of several days carries their total and their number", () => {
  const buckets = bucketCounts(DAYS, "month");
  const points = bandPoints(buckets, 0);
  assert.deepEqual(points, [
    [at("2019-06-28"), 180, 3],
    [at("2019-07-01"), 120, 2],
  ]);
});

test("one day is named without a span", () => {
  const html = bandsTooltip(hover(bucketCounts(DAYS, "day"), at("2019-07-01")));
  assert.equal(html.split("<br>")[0], "2019-07-01");
});

test("a longer bucket says how far it reaches", () => {
  const html = bandsTooltip(hover(bucketCounts(DAYS, "month"), at("2019-06-28")));
  assert.equal(html.split("<br>")[0], "2019-06-28 + 2 days");
});

test("the bands are listed the way they sit on the chart, smallest band first", () => {
  // The smallest band is the most numerous, so its line runs along the top and
  // 1000+ BTC runs along the bottom. The tooltip read the other way up, which
  // is a true ordering and not the one under the pointer: a reader checking a
  // row against its line had to invert one of the two in their head.
  const html = bandsTooltip(hover(bucketCounts(DAYS, "day"), at("2019-07-01")));
  assert.deepEqual(html.split("<br>").slice(1), [
    "small: <strong>50</strong>",
    "large: <strong>50</strong>",
  ]);
});

// The tooltip says the date, the band and how many transactions were in it.
// Nothing else: a percentage beside a count is a second measure the axis does
// not show, and reading two at once is what made it confusing.
test("the tooltip is the date, the band and the count, and nothing more", () => {
  const grouped = new Intl.NumberFormat("en-GB");
  const buckets = [{ date: "2020-01-01", counts: [2758892, 6317], days: 1 }];
  const html = bandsTooltip(hover(buckets, at("2020-01-01")), grouped.format);
  assert.deepEqual(html.split("<br>"), [
    "2020-01-01",
    "small: <strong>2,758,892</strong>",
    "large: <strong>6,317</strong>",
  ]);
  assert.doesNotMatch(html, /%/);
});

test("a band left blank says so rather than reading as a count", () => {
  const html = bandsTooltip([{ seriesName: "large", value: [at("2020-01-01"), null, 1] }]);
  assert.match(html, /large: <strong>none<\/strong>$/);
});

test("a band switched off in the legend is simply not listed", () => {
  const hovered = hover(bucketCounts(DAYS, "day"), at("2019-07-01"));
  const html = bandsTooltip(hovered.filter((one) => one.seriesName !== "large"));
  assert.deepEqual(html.split("<br>"), ["2019-07-01", "small: <strong>50</strong>"]);
});

test("nothing under the pointer is no tooltip rather than a broken one", () => {
  assert.equal(bandsTooltip([]), "");
  assert.equal(bandsTooltip(undefined), "");
});

// The bug this module exists to prevent: the tooltip was built once, over a
// table of the buckets of that moment, while a zoom rebuilt only the series.
// At a finer detail every lookup then missed except the days that started one
// of the old buckets -- a tooltip on the first of the month and nowhere else.
test("the tooltip answers for the points it is given, not the ones it was built with", () => {
  const coarse = bucketCounts(DAYS, "month");
  const fine = bucketCounts(DAYS, "day");
  // The formatter as the chart holds it: made once, from the coarse buckets.
  const formatter = (params) => bandsTooltip(params);
  assert.equal(formatter(hover(coarse, at("2019-06-28"))).split("<br>")[0], "2019-06-28 + 2 days");

  for (const row of DAYS) {
    const html = formatter(hover(fine, at(row.date)));
    assert.equal(html.split("<br>")[0], row.date, `no tooltip on ${row.date}`);
  }
});

test("every point a day-detail series holds has a tooltip", () => {
  const buckets = bucketCounts(DAYS, "day");
  for (const point of bandPoints(buckets, 0)) {
    assert.notEqual(bandsTooltip(hover(buckets, point[0])), "");
  }
});
