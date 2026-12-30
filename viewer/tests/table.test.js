import { test } from "node:test";
import assert from "node:assert/strict";

import { FEATURES, SMA, computeFeatures } from "../features/price.js";
import { FEATURES as ONCHAIN_FEATURES } from "../features/onchain.js";
import { SELECTIONS, mergeTables, selectionFor, tableFrom, tablesFrom } from "../features/table.js";
import { UNITS, unitSuffix, unitsClause } from "../features/units.js";

// The same synthetic walk the feature tests use: long enough that every window
// has somewhere to fill.
function walk(count = 900, first = Date.UTC(2020, 0, 1)) {
  const rows = [];
  let close = 100;
  for (let day = 0; day < count; day += 1) {
    const step = Math.sin(day / 7) * 2 + Math.cos(day / 31) * 3;
    const open = close;
    close = Math.max(1, open + step);
    rows.push({
      date: new Date(first + day * 86400000).toISOString().slice(0, 10),
      open,
      high: Math.max(open, close) + Math.abs(step) * 0.4 + 0.1,
      low: Math.min(open, close) - Math.abs(step) * 0.4 - 0.1,
      close,
      volume: 1000 + day,
    });
  }
  return rows;
}

const PRICE = walk();
// The chain files start years earlier than the exchange's: the merged axis has
// to be the union, or the on-chain series would be cut to the price's first day.
const AMOUNTS = walk(1200, Date.UTC(2019, 0, 1))
  .map((row) => ({ date: row.date, amount: 1000 + row.close }));
const BANDS = {
  // Deliberately not the labels the published file uses. The bands are named
  // by the dataset, and a selection that names them here instead would pass a
  // test written with the real names by sheer luck.
  labels: ["under a lot", "about a lot", "rather a lot"],
  rows: AMOUNTS.map((row, day) => ({ date: row.date, counts: [100 + day, 50, 5] })),
};
const PUBLISHED = {
  price: PRICE,
  amounts: AMOUNTS,
  bands: BANDS,
  fees: AMOUNTS.map((row, day) => ({ date: row.date, fees: 10 + day, medianRate: day === 0 ? null : 2 })),
  coins: AMOUNTS.map((row, day) => ({ date: row.date, created: 900 + day, spent: 800 })),
  addresses: AMOUNTS.map((row, day) => ({
    date: row.date, addresses: [7000 + day, 60, 4], bitcoin: [1.5, 90, 3000 + day],
  })),
};
const GROUPS = ["price", "amounts", "bands", "on-chain", "fees", "coins", "addresses", "bitcoin held",
  "chain indicators"];

// --- the merge ---------------------------------------------------------------

test("tables meet on the union of their days, not on the longest of them", () => {
  const merged = mergeTables([
    { name: "left", dates: ["2024-01-02", "2024-01-03"], series: { a: [1, 2] } },
    { name: "right", dates: ["2024-01-01", "2024-01-03"], series: { b: [10, 30] } },
  ]);
  assert.deepEqual(merged.dates, ["2024-01-01", "2024-01-02", "2024-01-03"]);
  // A day a table does not have is a gap in that series, not a shift in it.
  assert.deepEqual(merged.series.a, [null, 1, 2]);
  assert.deepEqual(merged.series.b, [10, null, 30]);
});

test("a name two tables both hold is refused, rather than one of them winning", () => {
  assert.throws(() => mergeTables([
    { name: "left", dates: ["2024-01-01"], series: { close: [1] } },
    { name: "right", dates: ["2024-01-01"], series: { close: [2] } },
  ]), /two tables both hold "close"/);
});

test("which table a series came out of is kept, because the picker groups by it", () => {
  const merged = mergeTables([
    { name: "left", dates: ["2024-01-01"], series: { a: [1], b: [2] } },
    { name: "right", dates: ["2024-01-01"], series: { c: [3] } },
  ]);
  assert.deepEqual(merged.groups, [
    { name: "left", series: ["a", "b"] },
    { name: "right", series: ["c"] },
  ]);
});

// --- what the five tabs showed ----------------------------------------------
//
// The tabs were the reason a price feature could not be drawn against an
// on-chain one: separate views, separate payloads, one date axis each. The
// table is one axis, so this is the test that nothing was lost in merging
// them -- every series any of the five showed is here and reachable.

const TABLE = tableFrom(PUBLISHED);

test("every series the five views showed is in the one table", () => {
  for (const name of FEATURES) assert.ok(name in TABLE.series, name);
  for (const name of ONCHAIN_FEATURES) assert.ok(name in TABLE.series, name);
  for (const label of BANDS.labels) assert.ok(label in TABLE.series, label);
  assert.ok("daily_amount" in TABLE.series);
  assert.deepEqual(TABLE.groups.map((one) => one.name), GROUPS);
});

test("a price series and a chain series land on the same row", () => {
  // What the tabs made impossible. Both files hold this day, so both answer.
  const day = PRICE[500].date;
  const at = TABLE.dates.indexOf(day);
  assert.ok(at >= 0);
  assert.equal(TABLE.series.close[at], PRICE[500].close);
  assert.equal(TABLE.series.daily_amount[at],
    AMOUNTS.find((row) => row.date === day).amount);
});

test("the axis reaches back to the chain's first day, before the price exists", () => {
  assert.equal(TABLE.dates[0], AMOUNTS[0].date);
  assert.ok(TABLE.dates[0] < PRICE[0].date, "the chain file starts earlier");
  assert.equal(TABLE.series.close[0], null, "and the price says nothing there");
  assert.equal(TABLE.series.daily_amount[0], AMOUNTS[0].amount);
});

test("the tables are kept apart until they are merged, so they can be grouped", () => {
  const apart = tablesFrom(PUBLISHED);
  assert.deepEqual(apart.map((one) => one.name), GROUPS);
  assert.equal(apart[0].dates.length, PRICE.length, "the price table holds the price's days");
  assert.equal(apart[1].dates.length, AMOUNTS.length);
});

test("fees, coins and addresses are read as their files state them", () => {
  const at = 40;
  assert.equal(TABLE.series.median_fee_rate[0], null, "a day that paid nothing to measure");
  assert.equal(TABLE.series.median_fee_rate[at], 2);
  assert.equal(TABLE.series.daily_fees[at], 50);
  assert.equal(TABLE.series.coins_created[at], 940);
  assert.equal(TABLE.series.coins_spent[at], 800);
  // Named as the file's own header names them, for each of its bands.
  assert.equal(TABLE.series["addresses with under a lot"][at], 7040);
  assert.equal(TABLE.series["bitcoin in addresses with rather a lot"][at], 3040);
  assert.equal(TABLE.units["addresses with under a lot"], "addresses");
  assert.equal(TABLE.units["bitcoin in addresses with rather a lot"], "btc");
  assert.equal(unitSuffix("median_fee_rate", TABLE.units), "sat/vB");
});

test("a file the data does not have leaves its series out", () => {
  const older = tableFrom({ ...PUBLISHED, fees: null, coins: null, addresses: null });
  assert.deepEqual(older.groups.map((one) => one.name), [...GROUPS.slice(0, 4), "chain indicators"]);
  assert.ok(!("median_fee_rate" in older.series));
  // The indicators made from the files that are there stay.
  assert.ok("amount_7" in older.series);
  assert.ok(!("splitting_7" in older.series));
});

// --- the selections ----------------------------------------------------------

test("a selection names its series, and a group selection asks the dataset", () => {
  const byId = new Map(SELECTIONS.map((one) => [one.id, one]));
  assert.deepEqual(selectionFor(byId.get("price"), TABLE),
    ["close", "sma_5", "sma_10", "sma_20", "sma_30"]);
  // The bands are named by the file, not by this repository, so the selection
  // takes the group and gets whatever the dataset called them.
  assert.deepEqual(selectionFor(byId.get("bands"), TABLE), BANDS.labels);
  assert.deepEqual(selectionFor(byId.get("onchain"), TABLE), ONCHAIN_FEATURES);
});

test("a selection naming a series the table lost says less, not nothing", () => {
  const gone = { id: "x", series: ["close", "no_such_feature", "open"] };
  assert.deepEqual(selectionFor(gone, TABLE), ["close", "open"]);
  const missing = { id: "y", group: "no such group" };
  assert.deepEqual(selectionFor(missing, TABLE), []);
});

test("every selection draws something from a table built the usual way", () => {
  for (const selection of SELECTIONS) {
    assert.ok(selectionFor(selection, TABLE).length > 0, selection.id);
  }
});

// --- the averages the price view used to own ---------------------------------

test("the moving averages are features now, and are the mean of the window", () => {
  assert.deepEqual(SMA, ["sma_5", "sma_10", "sma_20", "sma_30"]);
  const { series } = computeFeatures(PRICE);
  const at = 300;
  for (const window of [5, 10, 20, 30]) {
    const closes = PRICE.slice(at - window + 1, at + 1).map((row) => row.close);
    const mean = closes.reduce((sum, value) => sum + value, 0) / window;
    assert.ok(Math.abs(series[`sma_${window}`][at] - mean) < 1e-9, `sma_${window}`);
  }
  // Empty until the window has filled, like every other feature here.
  assert.equal(series.sma_30[28], null);
  assert.ok(series.sma_30[29] !== null);
});

// ------------------------------------------------------------------- units

test("every series in the table says what it is in", () => {
  // The one that matters over time. A feature added without a unit draws a
  // chart that prints 91.5k and leaves the reader to guess, and nothing else
  // here would notice: the series computes, merges and draws perfectly well.
  const undeclared = Object.keys(TABLE.series).filter((name) => !(name in TABLE.units));
  assert.deepEqual(undeclared, [], `series with no unit: ${undeclared.join(", ")}`);
  const unknown = Object.entries(TABLE.units)
    .filter(([, key]) => !(key in UNITS))
    .map(([name, key]) => `${name}: ${key}`);
  assert.deepEqual(unknown, [], `units nothing defines: ${unknown.join(", ")}`);
});

test("a unit is read off the formula, not off the name", () => {
  // The pairs that differ by a division, which is the reason this is written
  // down rather than guessed from a suffix.
  assert.equal(TABLE.units.atr, "usdt");
  assert.equal(TABLE.units.atr_pct, "fraction_of_price");
  assert.equal(TABLE.units.candle_range, "usdt");
  assert.equal(TABLE.units.body_to_range_ratio, "signed_share");
  assert.equal(TABLE.units.volume, "btc");
  assert.equal(TABLE.units.volume_log1p, "log_btc");
  assert.equal(TABLE.units.volume_z, "sd");

  // The bands are named for a value in BTC and counted in transactions, so
  // the label and the unit disagree on purpose.
  for (const label of BANDS.labels) assert.equal(TABLE.units[label], "transactions");
  assert.equal(TABLE.units.daily_amount, "btc");
});

test("the price is in the token the pair quotes, not in dollars", () => {
  // The dataset is Binance's BTCUSDT. Calling it US dollars is a claim the
  // data does not support, and USDT has not always held its peg.
  for (const name of ["open", "high", "low", "close", ...SMA]) {
    assert.equal(TABLE.units[name], "usdt", name);
  }
  assert.equal(UNITS.usdt.short, "USDT");
  assert.match(UNITS.usdt.phrase, /USDT/);
});

test("merging keeps a unit with the series it belongs to", () => {
  const merged = mergeTables([
    { name: "a", dates: ["2024-01-01"], series: { one: [1] }, units: { one: "btc" } },
    { name: "b", dates: ["2024-01-01"], series: { two: [2] }, units: { two: "days" } },
    // A table that declares none: its series still merge, and say nothing.
    { name: "c", dates: ["2024-01-01"], series: { three: [3] } },
  ]);
  assert.deepEqual(merged.units, { one: "btc", two: "days" });
  assert.ok("three" in merged.series);
});

test("a subtitle names each unit once, in the order the series are drawn", () => {
  assert.equal(unitsClause(["close", "sma_5", "sma_10"], TABLE.units), "USDT per BTC");
  assert.equal(unitsClause(["close", "volume"], TABLE.units), "USDT per BTC and BTC");
  assert.equal(
    unitsClause(["volume", "close", "run_length_up"], TABLE.units),
    "BTC, USDT per BTC and days",
  );
  assert.equal(unitsClause([], TABLE.units), "");
});

test("a series with no unit makes the sentence say so", () => {
  // Rather than naming two units for a chart drawing three series, which
  // reads as though it had named them all.
  assert.equal(unitsClause(["close", "mystery"], TABLE.units),
    "USDT per BTC, and some not recorded");
  assert.equal(unitsClause(["mystery"], TABLE.units), "units not recorded");
});

test("only a real unit goes beside the number", () => {
  // A count of standard deviations or a share of a range is in nothing, and a
  // word after the figure would be a unit invented to fill the space.
  assert.equal(unitSuffix("close", TABLE.units), "USDT");
  assert.equal(unitSuffix("volume", TABLE.units), "BTC");
  assert.equal(unitSuffix("run_length_up", TABLE.units), "days");
  assert.equal(unitSuffix("ONCHAIN_TX_WHALE", TABLE.units), "tx");
  assert.equal(unitSuffix("ER_20", TABLE.units), "");
  assert.equal(unitSuffix("band_pos", TABLE.units), "");
  assert.equal(unitSuffix("mystery", TABLE.units), "");
});
