import { test } from "node:test";
import assert from "node:assert/strict";

import { bandShares, bucketCounts, pickDetail, pointsFor } from "../buckets.js";

const days = (count, from = "2020-01-01") => {
  const start = new Date(`${from}T00:00:00Z`).getTime();
  return Array.from({ length: count }, (unused, index) => ({
    date: new Date(start + index * 86400000).toISOString().slice(0, 10),
    counts: [1, index],
  }));
};

test("a window of years is drawn by month, a window of months by day", () => {
  assert.equal(pickDetail(18 * 365), "month");
  assert.equal(pickDetail(8 * 365 + 1), "month");
  assert.equal(pickDetail(8 * 365), "week");
  assert.equal(pickDetail(2 * 365 + 1), "week");
  assert.equal(pickDetail(2 * 365), "day");
  assert.equal(pickDetail(30), "day");
});

test("day detail keeps every row", () => {
  const rows = days(10);
  const buckets = bucketCounts(rows, "day");
  assert.equal(buckets.length, 10);
  assert.deepEqual(buckets[3].counts, [1, 3]);
  assert.equal(buckets[3].days, 1);
});

test("weeks are counted from the first row, so the leftmost is a whole week", () => {
  // 2020-01-01 was a Wednesday: calendar weeks would make the first bucket a
  // stub of five days.
  const buckets = bucketCounts(days(21, "2020-01-01"), "week");
  assert.equal(buckets.length, 3);
  assert.deepEqual(buckets.map((bucket) => bucket.days), [7, 7, 7]);
  assert.equal(buckets[0].date, "2020-01-01");
  assert.equal(buckets[1].date, "2020-01-08");
});

test("a partial last week is still a bucket", () => {
  const buckets = bucketCounts(days(10), "week");
  assert.deepEqual(buckets.map((bucket) => bucket.days), [7, 3]);
});

test("months follow the calendar and keep their first day", () => {
  const buckets = bucketCounts(days(70, "2020-01-15"), "month");
  assert.deepEqual(buckets.map((bucket) => bucket.date), ["2020-01-15", "2020-02-01", "2020-03-01"]);
  assert.deepEqual(buckets.map((bucket) => bucket.days), [17, 29, 24]);
});

test("counts are summed across the bucket", () => {
  const buckets = bucketCounts(days(7), "week");
  assert.deepEqual(buckets[0].counts, [7, 0 + 1 + 2 + 3 + 4 + 5 + 6]);
});

test("gaps do not create empty buckets", () => {
  const rows = [
    { date: "2020-01-01", counts: [1] },
    { date: "2020-06-01", counts: [2] },
  ];
  assert.equal(bucketCounts(rows, "month").length, 2);
});

test("nothing in, nothing out", () => {
  assert.deepEqual(bucketCounts([], "week"), []);
});

test("an unknown detail is refused rather than guessed", () => {
  assert.throws(() => bucketCounts(days(3), "fortnight"), /no detail/);
});

test("shares are of the bucket's total, not an average of daily shares", () => {
  // A quiet day where the band is everything, then a busy day where it is
  // almost nothing. Averaging the daily shares would say 50%; the share of the
  // period's transactions is 1 in 101.
  const rows = [
    { date: "2020-01-01", counts: [1, 0] },
    { date: "2020-01-02", counts: [0, 100] },
  ];
  const [shares] = bandShares(bucketCounts(rows, "week"));
  assert.ok(Math.abs(shares[0] - (1 / 101) * 100) < 1e-9);
  assert.ok(Math.abs(shares[0] + shares[1] - 100) < 1e-9);
});

test("a bucket with no transactions is zeroes, not a division by zero", () => {
  const [shares] = bandShares(bucketCounts([{ date: "2020-01-01", counts: [0, 0] }], "day"));
  assert.deepEqual(shares, [0, 0]);
});

test("shares always add to a hundred where there is anything to share", () => {
  const buckets = bucketCounts(days(30), "week");
  for (const shares of bandShares(buckets)) {
    assert.ok(Math.abs(shares.reduce((sum, value) => sum + value, 0) - 100) < 1e-9);
  }
});

test("the point count is what a stack would hold", () => {
  assert.equal(pointsFor(bucketCounts(days(365 * 4), "week"), 8), 209 * 8);
});
