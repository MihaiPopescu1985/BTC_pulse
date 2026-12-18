import { test } from "node:test";
import assert from "node:assert/strict";

import {
  diff,
  ewmMean,
  forwardFill,
  rolling,
  rollingAgeOfExtreme,
  rollingMax,
  rollingMean,
  rollingMin,
  rollingSlope,
  rollingStd,
  rollingSum,
  shift,
} from "../features/series.js";

test("a window short of its width is a gap, not a partial average", () => {
  // A partial average would make a 200-day feature appear on day 3.
  assert.deepEqual(rollingMean([1, 2, 3, 4], 3), [null, null, 2, 3]);
});

test("a gap anywhere in the window makes the whole window a gap", () => {
  assert.deepEqual(rollingMean([1, null, 3, 4, 5], 3), [null, null, null, null, 4]);
});

test("the standard deviation divides by n, not n-1", () => {
  // Population, matching ddof=0: over [1,2,3] that is sqrt(2/3), not 1.
  const got = rollingStd([1, 2, 3], 3)[2];
  assert.ok(Math.abs(got - Math.sqrt(2 / 3)) < 1e-12, `got ${got}`);
});

test("a window that does not vary has no spread", () => {
  assert.equal(rollingStd([5, 5, 5], 3)[2], 0);
});

test("diff over n periods compares against n steps back", () => {
  assert.deepEqual(diff([10, 11, 13, 16], 2), [null, null, 3, 5]);
});

test("shift moves values later and leaves a gap at the front", () => {
  assert.deepEqual(shift([1, 2, 3], 1), [null, 1, 2]);
});

test("a sum needs its whole window too", () => {
  assert.deepEqual(rollingSum([1, 2, 3, 4], 2), [null, 3, 5, 7]);
});

test("the slope of a straight line is its gradient", () => {
  const got = rollingSlope([0, 2, 4, 6, 8], 5)[4];
  assert.ok(Math.abs(got - 2) < 1e-12, `got ${got}`);
});

test("the slope of a flat line is zero", () => {
  assert.equal(rollingSlope([7, 7, 7, 7], 4)[3], 0);
});

test("the slope is read forwards: a falling line gives a negative gradient", () => {
  // Centring x the other way would silently flip every trend feature's sign.
  assert.ok(rollingSlope([8, 6, 4, 2], 4)[3] < 0);
});

test("the age of the extreme is 0 when the newest value is the extreme", () => {
  assert.equal(rollingAgeOfExtreme([1, 2, 5], 3, "max")[2], 0);
  assert.equal(rollingAgeOfExtreme([5, 2, 1], 3, "min")[2], 0);
});

test("the age of the extreme counts back to it", () => {
  assert.equal(rollingAgeOfExtreme([9, 2, 1], 3, "max")[2], 2);
});

test("a tie at the extreme reports the earliest day that reached it", () => {
  // The later day is just as high; what is being asked is how long the level
  // has stood, so the first day to reach it is the answer.
  assert.equal(rollingAgeOfExtreme([5, 5, 1], 3, "max")[2], 2);
});

test("the exponential mean starts from the first value, unadjusted", () => {
  const span = 3;
  const alpha = 2 / (span + 1);
  const got = ewmMean([1, 2, 3], span, 1);
  assert.equal(got[0], 1);
  assert.ok(Math.abs(got[1] - ((1 - alpha) * 1 + alpha * 2)) < 1e-12);
});

test("the exponential mean withholds a value until it has seen enough", () => {
  assert.deepEqual(ewmMean([1, 2, 3], 3, 3).slice(0, 2), [null, null]);
  assert.ok(ewmMean([1, 2, 3], 3, 3)[2] !== null);
});

test("a gap delays the exponential mean by one and does not reset it", () => {
  // Only values actually seen count towards the minimum, so a leading gap --
  // which is what the first return always is -- pushes the first result along.
  const withGap = ewmMean([null, 1, 2, 3], 3, 3);
  assert.equal(withGap[2], null);
  assert.ok(withGap[3] !== null);
});

test("forward fill carries the last value over gaps and leaves leading ones", () => {
  assert.deepEqual(forwardFill([null, 1, null, null, 2, null]), [null, 1, 1, 1, 2, 2]);
});

test("a reducer is given the bounds of its own window, and the series itself", () => {
  // The windows are read where they lie, so an off-by-one in the bounds would
  // feed a feature the day before its window or leave out the day it is for,
  // and every value would still look plausible.
  const values = [10, 20, 30, 40];
  const seen = [];
  rolling(values, 3, (series, start, end) => {
    assert.equal(series, values, "the series is read, not copied");
    seen.push([start, end]);
    return 0;
  });
  assert.deepEqual(seen, [
    [0, 2],
    [1, 3],
  ]);
});

test("a gap at either edge of a window counts, not only one in the middle", () => {
  // The gaps are counted once up front and each window asks by subtracting,
  // which is where an off-by-one shows: as a window that tolerates a gap on
  // its first or its last day.
  assert.deepEqual(rollingSum([null, 2, 3], 3), [null, null, null]);
  assert.deepEqual(rollingSum([1, null, 3], 3), [null, null, null]);
  assert.deepEqual(rollingSum([1, 2, null], 3), [null, null, null]);
});

test("a window recovers once the gap has passed out of it", () => {
  // A gap must not latch: by the third day it is behind the window.
  assert.deepEqual(rollingMean([null, 2, 4, 6], 2), [null, null, 3, 5]);
});

test("the extremes are the window's own, not the whole series'", () => {
  assert.deepEqual(rollingMax([1, 9, 2, 3], 2), [null, 9, 9, 3]);
  assert.deepEqual(rollingMin([1, 9, 2, 3], 2), [null, 1, 2, 2]);
});

test("an extreme needs its whole window too", () => {
  assert.deepEqual(rollingMax([1, null, 3], 2), [null, null, null]);
  assert.deepEqual(rollingMin([1, null, 3], 2), [null, null, null]);
});

test("a window wider than the series is all gaps", () => {
  // Not an error, and not a narrower window: a 200-day feature on a 3-day
  // series has nothing to say yet.
  assert.deepEqual(rollingMean([1, 2, 3], 10), [null, null, null]);
});
