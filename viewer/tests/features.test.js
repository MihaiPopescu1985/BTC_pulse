import { test } from "node:test";
import assert from "node:assert/strict";

import { FEATURES, computeFeatures } from "../features/price.js";
import { detectSwings } from "../features/swings.js";
import {
  FEATURES as ONCHAIN_FEATURES,
  computeOnchainFeatures,
  percentChange,
  rollingZScore,
} from "../features/onchain.js";

// A synthetic walk, long enough that every window has somewhere to fill.
function walk(count = 900) {
  const rows = [];
  let close = 100;
  for (let day = 0; day < count; day += 1) {
    const step = Math.sin(day / 7) * 2 + Math.cos(day / 31) * 3;
    const open = close;
    close = Math.max(1, open + step);
    const high = Math.max(open, close) + Math.abs(step) * 0.4 + 0.1;
    const low = Math.min(open, close) - Math.abs(step) * 0.4 - 0.1;
    const date = new Date(Date.UTC(2020, 0, 1 + day)).toISOString().slice(0, 10);
    rows.push({ date, open, high, low, close, volume: 1000 + day });
  }
  return rows;
}

const ROWS = walk();
const COMPUTED = computeFeatures(ROWS);

test("every declared feature is produced, and nothing else", () => {
  assert.deepEqual(Object.keys(COMPUTED.series), FEATURES);
});

test("every series is as long as the input, so one date axis fits all", () => {
  for (const name of FEATURES) {
    assert.equal(COMPUTED.series[name].length, ROWS.length, `${name} is the wrong length`);
  }
});

test("the OHLCV columns are passed through untouched", () => {
  assert.equal(COMPUTED.series.close[10], ROWS[10].close);
  assert.equal(COMPUTED.series.volume[10], ROWS[10].volume);
});

test("a 200-day window has nothing to say on day 199", () => {
  assert.equal(COMPUTED.series.TS_200[198], null);
  assert.ok(COMPUTED.series.TS_200[250] !== null);
});

test("no feature contains an infinity", () => {
  // A vanished denominator is missing data, not an enormous measurement.
  for (const name of FEATURES) {
    const bad = COMPUTED.series[name].findIndex(
      (value) => value !== null && !Number.isFinite(value),
    );
    assert.equal(bad, -1, `${name} is not finite at row ${bad}`);
  }
});

test("the first return is a gap, because there is nothing before it", () => {
  assert.equal(COMPUTED.series.r1[0], null);
});

test("the efficiency ratio stays between 0 and 1", () => {
  for (const value of COMPUTED.series.ER_50) {
    if (value === null) continue;
    assert.ok(value >= 0 && value <= 1, `out of range: ${value}`);
  }
});

test("band position and close-in-range are clipped to 0..1", () => {
  for (const name of ["band_pos", "close_in_range"]) {
    for (const value of COMPUTED.series[name]) {
      if (value === null) continue;
      assert.ok(value >= 0 && value <= 1, `${name} out of range: ${value}`);
    }
  }
});

test("the wick ratios and the body share the same range", () => {
  // body + upper wick + lower wick covers the candle, so each is a fraction of
  // it and the three cannot sum past one in magnitude.
  for (let row = 0; row < ROWS.length; row += 1) {
    const body = Math.abs(COMPUTED.series.body_to_range_ratio[row]);
    const upper = COMPUTED.series.upper_wick_ratio[row];
    const lower = COMPUTED.series.lower_wick_ratio[row];
    assert.ok(upper >= -1e-12 && lower >= -1e-12, `negative wick at ${row}`);
    assert.ok(body + upper + lower <= 1 + 1e-9, `over one at ${row}`);
  }
});

test("a rising run counts up and the falling counter stays at zero", () => {
  const rows = [100, 101, 102, 103].map((close, day) => ({
    date: `2020-01-0${day + 1}`,
    open: close,
    high: close + 1,
    low: close - 1,
    close,
    volume: 1,
  }));
  const { series } = computeFeatures(rows);
  assert.deepEqual(series.run_length_up, [0, 1, 2, 3]);
  assert.deepEqual(series.run_length_down, [0, 0, 0, 0]);
});

test("a day of no change ends both runs rather than extending either", () => {
  const closes = [100, 101, 101, 102];
  const rows = closes.map((close, day) => ({
    date: `2020-01-0${day + 1}`,
    open: close,
    high: close + 1,
    low: close - 1,
    close,
    volume: 1,
  }));
  const { series } = computeFeatures(rows);
  assert.deepEqual(series.run_length_up, [0, 1, 0, 1]);
});

test("computing features needs at least one row", () => {
  assert.throws(() => computeFeatures([]), /at least one price row/);
});

// ------------------------------------------------------------------- swings

test("swings alternate direction", () => {
  const { swings } = detectSwings(ROWS);
  assert.ok(swings.length > 1, "the synthetic walk should produce swings");
  for (let index = 1; index < swings.length; index += 1) {
    assert.notEqual(swings[index].direction, swings[index - 1].direction);
  }
});

test("each swing starts where the previous one ended", () => {
  const { swings } = detectSwings(ROWS);
  for (let index = 1; index < swings.length; index += 1) {
    assert.equal(swings[index].start_date, swings[index - 1].end_date);
  }
});

test("an upswing gains and a downswing loses", () => {
  const { swings } = detectSwings(ROWS);
  for (const swing of swings) {
    if (swing.direction === "up") assert.ok(swing.amplitude_pct > 0, "up swing should gain");
    else assert.ok(swing.amplitude_pct < 0, "down swing should lose");
  }
});

test("duration is the whole days between the two pivots", () => {
  const { swings } = detectSwings(ROWS);
  for (const swing of swings) {
    const days =
      (Date.parse(`${swing.end_date}T00:00:00Z`) - Date.parse(`${swing.start_date}T00:00:00Z`)) /
      86400000;
    assert.equal(swing.duration_days, days);
  }
});

test("a larger threshold finds no more swings than a smaller one", () => {
  const loose = detectSwings(ROWS, { atrWindow: 14, reversalK: 1 }).swings.length;
  const tight = detectSwings(ROWS, { atrWindow: 14, reversalK: 3 }).swings.length;
  assert.ok(tight <= loose, `${tight} with k=3 should not exceed ${loose} with k=1`);
});

test("the search starts only once the ATR exists", () => {
  const { from } = detectSwings(ROWS, { atrWindow: 14, reversalK: 1.5 });
  assert.equal(from, ROWS[13].date);
});

test("too few ATR-valid rows is refused rather than guessed at", () => {
  assert.throws(() => detectSwings(ROWS.slice(0, 15)), /Not enough ATR-valid rows/);
});

// ------------------------------------------------------------------ on-chain

const AMOUNTS = Array.from({ length: 500 }, (_, day) => ({
  date: new Date(Date.UTC(2020, 0, 1 + day)).toISOString().slice(0, 10),
  amount: 1000 + day * 3 + (day % 7) * 50,
}));
const TX_SIZE = {
  labels: ["a", "b", "c", "d"],
  rows: AMOUNTS.map((row, day) => ({
    date: row.date,
    counts: [100 + day, 50, 20 + (day % 5), 5],
  })),
};

test("every declared on-chain feature is produced", () => {
  const { series } = computeOnchainFeatures(AMOUNTS, TX_SIZE);
  assert.deepEqual(Object.keys(series), ONCHAIN_FEATURES);
});

test("the whale, mid and small counts cover every band exactly once", () => {
  const { series } = computeOnchainFeatures(AMOUNTS, TX_SIZE);
  const row = 10;
  const total = TX_SIZE.rows[row].counts.reduce((sum, value) => sum + value, 0);
  assert.equal(
    series.ONCHAIN_TX_WHALE[row] + series.ONCHAIN_TX_MID[row] + series.ONCHAIN_TX_SMALL[row],
    total,
  );
});

test("the whale share is the whale count over all of them", () => {
  const { series } = computeOnchainFeatures(AMOUNTS, TX_SIZE);
  const row = 10;
  const counts = TX_SIZE.rows[row].counts;
  const total = counts.reduce((sum, value) => sum + value, 0);
  assert.ok(Math.abs(series.ONCHAIN_WHALE_SHARE[row] - counts[3] / total) < 1e-12);
});

test("a z-score tolerates gaps but not too many", () => {
  // Unlike the price features, the window may be incomplete: on-chain days go
  // missing rather than reading zero.
  const values = Array.from({ length: 100 }, (_, index) => (index % 2 ? null : index));
  const scored = rollingZScore(values, 50);
  assert.ok(scored[98] !== null, "half a window of values should be enough");

  const sparse = Array.from({ length: 100 }, (_, index) => (index % 20 ? null : index));
  assert.equal(rollingZScore(sparse, 50)[98], null, "a twentieth should not be");
});

test("a z-score over a window that does not vary is zero, not infinite", () => {
  const flat = new Array(60).fill(4);
  assert.equal(rollingZScore(flat, 50)[59], 0);
});

test("a day with no value is not a day whose value is zero", () => {
  // The window is read where it lies and absent days are stepped over. Were
  // one counted instead, it would enter the mean as a zero and the spread as a
  // whole mean's worth of deviation, so a sparse year would score differently
  // from the days it actually has.
  const present = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
  const withGap = [1, 2, 3, null, 4, 5, 6, 7, 8, 9, 10, 11];
  // Both windows hold the same eleven values and end on the same day, so the
  // gap is the only difference between them.
  const scored = rollingZScore(withGap, withGap.length)[withGap.length - 1];
  const plain = rollingZScore(present, present.length)[present.length - 1];
  assert.equal(scored, plain);
  assert.ok(scored > 0, `the last day is the highest, so it scores above the mean: ${scored}`);
});

test("the change after a gap compares with the last real value", () => {
  // Otherwise the day after a gap reads as a jump from nothing.
  const got = percentChange([10, null, 11]);
  assert.deepEqual(got.slice(0, 2), [null, null]);
  assert.ok(Math.abs(got[2] - 0.1) < 1e-12, `got ${got[2]}`);
});

test("a change from zero is a gap rather than an infinity", () => {
  assert.deepEqual(percentChange([0, 5]), [null, null]);
});



/* The indicators that each answer one question, on prices written out here. */

const priced = (closes, extra = {}) => closes.map((close, index) => ({
  date: new Date(Date.UTC(2020, 0, 1 + index)).toISOString().slice(0, 10),
  open: close, high: close, low: close, close, volume: 100, ...(extra[index] ?? {}),
}));
const near = (got, want) => assert.ok(Math.abs(got - want) < 1e-9, `${got} is not ${want}`);

test("a change is in percent, against the close so many days before", () => {
  const { series } = computeFeatures(priced([200, ...Array(29).fill(500), 250]));
  near(series.change_30.at(-1), 25);
  assert.equal(series.change_30.at(-2), null);
  assert.equal(series.change_200.at(-1), null);
});

test("a day's range is its highest price against its lowest", () => {
  const { series } = computeFeatures(priced([100, 100], { 1: { high: 110, low: 88 } }));
  near(series.day_range[1], 25);
  assert.equal(series.day_range[0], 0);
});

test("the distance from the highest price of the year is never above zero", () => {
  const closes = [900, ...Array(364).fill(80), 100];
  const { series } = computeFeatures(priced(closes, { 10: { high: 125 } }));
  assert.equal(series.from_high_365[363], null);
  near(series.from_high_365[364], 100 * (80 / 900 - 1));
  // The first day is more than a year back now, and a high counts, not only a close.
  near(series.from_high_365[365], -20);
  near(computeFeatures(priced([...closes, 200])).series.from_high_365[366], 0);
});

test("the falls' share is a half when both ways are as wild, and has both ends", () => {
  const back = Array.from({ length: 23 }, (_, day) => (day % 2 ? 110 : 100));
  // Twenty-one changes: ten one way and eleven the other, all of one size.
  near(computeFeatures(priced(back)).series.falls_share_21.at(-1), 11 / 21);
  const up = Array.from({ length: 22 }, (_, day) => 100 + day);
  assert.equal(computeFeatures(priced(up)).series.falls_share_21.at(-1), 0);
  assert.equal(computeFeatures(priced(up.reverse())).series.falls_share_21.at(-1), 1);
  // Nothing moved, so nothing has a share in it.
  assert.equal(computeFeatures(priced(Array(22).fill(5))).series.falls_share_21.at(-1), null);
});

test("wild falls are told from a price that falls", () => {
  const last = (changes) => computeFeatures(priced(
    changes.reduce((prices, change) => [...prices, prices.at(-1) * Math.exp(change)], [100]),
  )).series.wild_falls_21.at(-1);
  // Small rises and one sharp fall, whichever way the price went in the end.
  const sharp = [...Array(20).fill(0.01), -0.1];
  assert.ok(last(sharp) > 0.9);
  assert.ok(last(sharp.map((change) => change + 0.05)) > 0.9);
  near(last(sharp), last(sharp.map((change) => change - 0.05)));
  // The same turned over is the rest of the whole.
  near(last(sharp.map((change) => -change)), 1 - last(sharp));
  // A fall as steady as a rise has nothing wild in it.
  assert.equal(last(Array(21).fill(-0.02)), null);
});

test("a run is counted up while rising and below zero while falling", () => {
  const { series } = computeFeatures(priced([5, 6, 7, 6, 5, 4, 4, 5]));
  assert.deepEqual(series.run_length, [null, 1, 2, -1, -2, -3, 0, 1]);
});

test("the share of days that turned waits for days that could have", () => {
  const saw = Array.from({ length: 52 }, (_, day) => (day % 2 ? 110 : 100));
  const { series } = computeFeatures(priced(saw));
  // The first change has no direction before it.
  assert.equal(series.switch_rate_49[49], null);
  assert.equal(series.switch_rate_49[50], 1);
  const flat = [...saw];
  flat[51] = flat[50];
  near(computeFeatures(priced(flat)).series.switch_rate_49[51], 48 / 49);
});

test("the whole-week windows are as long as their names say", () => {
  for (const [name, first] of [["vol_21", 21], ["ER_21", 21], ["falls_share_21", 21], ["wild_falls_21", 21],
    ["relative_volume_21", 20], ["switch_rate_49", 50], ["change_200", 200], ["from_high_365", 364]]) {
    assert.equal(COMPUTED.series[name].findIndex((value) => value !== null), first, name);
  }
});
