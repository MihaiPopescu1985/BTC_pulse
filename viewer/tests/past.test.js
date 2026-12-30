import { test } from "node:test";
import assert from "node:assert/strict";

import { YEAR, againstYear, comparedWithYear, shareOfYearBelow } from "../features/past.js";

const upTo = (length) => Array.from({ length }, (_, index) => index);

test("a day higher than its whole year is at 100, and lower than all of it at 0", () => {
  assert.equal(shareOfYearBelow(upTo(YEAR + 1)).at(-1), 100);
  assert.equal(shareOfYearBelow(upTo(YEAR + 1).reverse()).at(-1), 0);
});

test("the share counts days, whatever the distance between them", () => {
  const year = upTo(YEAR);
  assert.equal(shareOfYearBelow([...year, 72.5]).at(-1), (100 * 73) / YEAR);
  // Another scale with the same order says the same.
  const stretched = [...year, 72.5].map((value) => Math.exp(value / 50));
  assert.equal(shareOfYearBelow(stretched).at(-1), (100 * 73) / YEAR);
});

test("a day with the same value counts half", () => {
  assert.equal(shareOfYearBelow(new Array(YEAR + 1).fill(7)).at(-1), 50);
  const year = [...new Array(YEAR - 1).fill(9), 5];
  assert.equal(shareOfYearBelow([...year, 5]).at(-1), 50 / YEAR);
});

test("a day without a whole year before it is a gap", () => {
  const shares = shareOfYearBelow(upTo(YEAR + 3));
  assert.ok(shares.slice(0, YEAR).every((share) => share === null));
  assert.ok(shares.slice(YEAR).every((share) => share === 100));

  const broken = upTo(2 * YEAR + 3);
  broken[YEAR + 1] = null;
  const after = shareOfYearBelow(broken);
  assert.equal(after[YEAR], 100);
  assert.ok(after.slice(YEAR + 1, 2 * YEAR + 2).every((share) => share === null));
  assert.equal(after[2 * YEAR + 2], 100, "the gap is more than a year back");
});

test("nothing older than a year counts, and nothing later", () => {
  const values = [...new Array(10).fill(99), ...new Array(YEAR).fill(1), 5];
  assert.equal(shareOfYearBelow(values).at(-1), 100);
  const day = values.length - 1;
  assert.equal(shareOfYearBelow([...values, 1000, -1000])[day], 100);
  assert.deepEqual(comparedWithYear([...values, 1000], day), { days: YEAR, lower: YEAR, higher: 0 });
});

test("one day can be compared with less than a year, and says with how much", () => {
  assert.deepEqual(comparedWithYear([3, 1, 2, 2], 3), { days: 3, lower: 1, higher: 1 });
  assert.deepEqual(comparedWithYear([3, null, 2], 2), { days: 1, lower: 0, higher: 1 });
  assert.deepEqual(comparedWithYear([4], 0), { days: 0, lower: 0, higher: 0 });
  assert.equal(comparedWithYear([3, null], 1), null);
});

test("a table against the past year keeps its days and holds only what was named", () => {
  const dates = upTo(YEAR + 1).map(String);
  const table = { dates, series: { a: upTo(YEAR + 1), b: upTo(YEAR + 1).reverse(), c: dates }, units: { a: "btc" } };
  const against = againstYear(table, ["b", "a"]);
  assert.equal(against.dates, dates);
  assert.deepEqual(Object.keys(against.series), ["b", "a"]);
  assert.equal(against.series.a.at(-1), 100);
  assert.equal(against.series.b.at(-1), 0);
  assert.deepEqual(against.units, { b: "year_share", a: "year_share" });
});
