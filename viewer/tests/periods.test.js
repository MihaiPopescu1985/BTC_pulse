import { test } from "node:test";
import assert from "node:assert/strict";

import { PRESET_NAMES, PRESETS, presetFor, rangeFor, spanDays } from "../periods.js";

const BOUNDS = { first: "2009-01-03", last: "2026-12-13" };

test("the presets are the ones the design asks for, in order", () => {
  assert.deepEqual(PRESET_NAMES, ["1M", "3M", "1Y", "4Y", "All"]);
  assert.equal(PRESETS["1Y"], 365);
  assert.equal(PRESETS.All, null);
});

test("a preset counts back from the last complete day, not from today", () => {
  assert.deepEqual(rangeFor("1M", BOUNDS), { from: "2026-11-13", to: "2026-12-13" });
  assert.deepEqual(rangeFor("1Y", BOUNDS), { from: "2025-12-13", to: "2026-12-13" });
});

test("counting back crosses a year boundary correctly", () => {
  assert.deepEqual(rangeFor("3M", { first: "2000-01-01", last: "2026-01-15" }),
    { from: "2025-10-17", to: "2026-01-15" });
});

test("counting back crosses a leap day correctly", () => {
  // 2024 was a leap year: 365 days back from 2025-03-01 is 2024-03-01, because
  // the 29th is one of the days counted.
  assert.deepEqual(rangeFor("1Y", { first: "2000-01-01", last: "2025-03-01" }),
    { from: "2024-03-01", to: "2025-03-01" });
});

// It used to be written as nothing. Nothing now means the default period, so
// the whole range says which days it is, like every other preset.
test("All is every day there is, and says which", () => {
  assert.deepEqual(rangeFor("All", BOUNDS), { from: BOUNDS.first, to: BOUNDS.last });
});

test("a preset longer than the data selects what exists", () => {
  assert.deepEqual(rangeFor("4Y", { first: "2025-06-01", last: "2026-12-13" }),
    { from: "2025-06-01", to: "2026-12-13" });
});

test("an unknown preset is refused rather than guessed", () => {
  assert.throws(() => rangeFor("6M", BOUNDS), /no preset/);
});

test("a range made by a preset is recognised as that preset", () => {
  for (const preset of PRESET_NAMES) {
    assert.equal(presetFor(rangeFor(preset, BOUNDS), BOUNDS), preset);
  }
});

test("the whole range spelled out is still All", () => {
  assert.equal(presetFor({ from: "2009-01-03", to: "2026-12-13" }, BOUNDS), "All");
});

test("a hand-dragged range matches no preset", () => {
  assert.equal(presetFor({ from: "2019-04-02", to: "2021-07-19" }, BOUNDS), null);
});

test("the span of the whole range is the whole range", () => {
  assert.equal(spanDays({ from: null, to: null }, BOUNDS), 6553);
  assert.equal(spanDays(rangeFor("1Y", BOUNDS), BOUNDS), 365);
  assert.equal(spanDays(rangeFor("1M", BOUNDS), BOUNDS), 30);
});
