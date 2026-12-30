import { againstYear } from "../features/past.js";
import { test } from "node:test";
import assert from "node:assert/strict";

import { UNITS, axisOf, unitOf, unitSuffix, unitsClause } from "../features/units.js";
import { UNITS as FEATURE_UNITS } from "../features/price.js";
import { tableFrom } from "../features/table.js";

/* Every table reads these units, so a key is spent if any of them spends it. */
const DAY = { date: "2024-01-01" };
const ALL_UNITS = tableFrom({
  price: [{ ...DAY, open: 1, high: 1, low: 1, close: 1, volume: 1 }],
  amounts: [{ ...DAY, amount: 1 }],
  bands: { labels: ["few", "some", "many"], rows: [{ ...DAY, counts: [1, 1, 1] }] },
  fees: [{ ...DAY, fees: 1, medianRate: 1 }],
  coins: [{ ...DAY, created: 1, spent: 1 }],
  addresses: [{ ...DAY, addresses: [1, 1, 1], bitcoin: [1, 1, 1] }],
}).units;

/* Every key in the table is reachable, or it is a phrase nobody reads. */
test("every declared unit is used by some series", () => {
  const table = { dates: ["2024-01-01"], series: { r1: [0] } };
  const used = new Set([...Object.values(ALL_UNITS), ...Object.values(againstYear(table, ["r1"]).units)]);
  for (const key of Object.keys(UNITS)) {
    assert.ok(used.has(key), `nothing is in ${key}`);
  }
});

test("every series names a unit the table defines", () => {
  for (const [name, key] of Object.entries(ALL_UNITS)) {
    assert.ok(key in UNITS, `${name} is in ${key}, which is not a unit`);
    assert.ok(unitOf(name, ALL_UNITS) !== null, `${name} resolves to nothing`);
  }
});

/* The fault this file was rewritten for: a phrase that described the six
 * volatilities as one estimator. Parkinson and Garman-Klass are built from the
 * day's own high, low, open and close and never read a return, and the
 * semi-volatilities leave half the days out. A reader told all six are a
 * standard deviation of log returns has been told something false about five. */
test("the volatilities are not all described as one estimator", () => {
  const vols = [
    "vol_20", "parkinson_vol", "garman_klass_vol",
    "ewma_vol", "upside_semi_vol", "downside_semi_vol",
  ];
  const phrases = new Set(vols.map((name) => unitOf(name, FEATURE_UNITS).phrase));
  assert.ok(phrases.size >= 3, `six volatilities share ${phrases.size} phrase(s)`);

  for (const name of ["parkinson_vol", "garman_klass_vol"]) {
    const phrase = unitOf(name, FEATURE_UNITS).phrase;
    assert.ok(!phrase.includes("close to close"),
      `${name} is built from the day's range, but says: ${phrase}`);
    assert.ok(phrase.includes("range"), `${name} never says what it reads: ${phrase}`);
  }
});

/* The reason the scale is said at all: the same quantity appears annualised in
 * an article, larger by the root of 365. Neither figure is wrong; a reader who
 * cannot tell which is which has no way to see that they agree. */
test("every volatility says it is per day", () => {
  const vols = [
    "vol_20", "parkinson_vol", "garman_klass_vol",
    "ewma_vol", "upside_semi_vol", "downside_semi_vol",
  ];
  for (const name of vols) {
    assert.equal(unitSuffix(name, FEATURE_UNITS), "/day", `${name} carries no scale`);
    assert.ok(unitOf(name, FEATURE_UNITS).phrase.startsWith("daily volatility"),
      `${name} does not say it is daily`);
  }
});

/* A chart mixing the three kinds names all three, because they are three
 * answers to "in what?" and not one repeated. The clause joins with commas,
 * so no phrase may carry one of its own. */
test("a chart of three kinds of volatility names three", () => {
  const clause = unitsClause(
    ["vol_20", "parkinson_vol", "upside_semi_vol"], FEATURE_UNITS,
  );
  assert.ok(clause.includes("close to close"), clause);
  assert.ok(clause.includes("range"), clause);
  assert.ok(clause.includes("one direction"), clause);
});

/* And one of the same kind at two windows still names it once. */
test("no volatility phrase carries a comma the clause would read as a join", () => {
  for (const key of ["volatility", "range_volatility", "semi_volatility"]) {
    assert.ok(!UNITS[key].phrase.includes(","),
      `${key} has a comma the joiner cannot be told from: ${UNITS[key].phrase}`);
  }
});

test("two series of one kind name it once", () => {
  const clause = unitsClause(["parkinson_vol", "garman_klass_vol"], FEATURE_UNITS);
  assert.equal(clause, unitOf("parkinson_vol", FEATURE_UNITS).phrase);
});

/* The split must not reach the chart. Three phrases are three descriptions of
 * one quantity; a second y-axis grown over a difference in wording would
 * invite exactly the misreading that one axis per chart exists to prevent. */
test("the three kinds of volatility share one axis", () => {
  const vols = [
    "vol_20", "parkinson_vol", "garman_klass_vol",
    "ewma_vol", "upside_semi_vol", "downside_semi_vol",
  ];
  const axes = new Set(vols.map((name) => axisOf(name, FEATURE_UNITS)));
  assert.equal(axes.size, 1, `volatilities sit on ${axes.size} axes`);
});

test("series in genuinely different things keep their own axes", () => {
  assert.notEqual(
    axisOf("close", FEATURE_UNITS), axisOf("vol_20", FEATURE_UNITS),
  );
  assert.notEqual(
    axisOf("volume", FEATURE_UNITS), axisOf("close", FEATURE_UNITS),
  );
});

/* An axis is only ever broader than a unit, never a regrouping of its own. */
test("an axis that is named is a unit that exists", () => {
  for (const [key, unit] of Object.entries(UNITS)) {
    if (unit.axis === undefined) continue;
    assert.ok(unit.axis in UNITS, `${key} points at ${unit.axis}, not a unit`);
    assert.equal(UNITS[unit.axis].short, unit.short,
      `${key} shares an axis with ${unit.axis} but not a scale`);
  }
});
