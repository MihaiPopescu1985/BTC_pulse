import { test } from "node:test";
import assert from "node:assert/strict";

import { QUESTIONS, questionOf } from "../features/questions.js";
import { FEATURES } from "../features/price.js";
import { UNITS as CHAIN } from "../features/chain.js";

test("every question belongs to a series that is computed", () => {
  // The fee rate is the one that is published as it is and not worked out here.
  const computed = new Set([...FEATURES, ...Object.keys(CHAIN), "median_fee_rate"]);
  for (const name of Object.keys(QUESTIONS)) assert.ok(computed.has(name), name);
  for (const name of Object.keys(CHAIN)) assert.ok(questionOf(name), `${name} has no question`);
});

test("there are twenty, no two the same, each a question with a way to read it", () => {
  const all = Object.values(QUESTIONS);
  assert.equal(all.length, 20);
  assert.equal(new Set(all.map((one) => one.asks)).size, 20);
  for (const { asks, reads } of all) {
    assert.match(asks, /^[A-Z].*[^?]\?$/);
    assert.match(reads, /^[A-Z0-9].*\.$/);
  }
});

test("a series without a question has an empty one", () => {
  assert.equal(questionOf("close"), "");
  assert.equal(questionOf("constructor"), "");
});
