import { test } from "node:test";
import assert from "node:assert/strict";

import { MONTH, changeText, describeCoins } from "../coins.js";

const rows = (...days) => days.map(([created, spent], index) => ({
  date: new Date(Date.UTC(2024, 0, 1 + index)).toISOString().slice(0, 10), created, spent,
}));
const asIs = (day) => day;

test("the sentence adds up the last month and nothing older", () => {
  const days = rows([9_000_000, 0], ...Array(MONTH).fill([1_000, 51_000]));
  assert.equal(describeCoins(days, asIs),
    "In the 30 days to 2024-01-31, 1.5M more coins were spent than created: more merging than splitting.");
});

test("more created than spent is splitting, and a tie is neither", () => {
  assert.match(describeCoins(rows([5, 1], [1, 2]), asIs),
    /^In the 2 days to 2024-01-02, 3 more coins were created than spent: more splitting/);
  assert.match(describeCoins(rows([5, 5]), asIs), /as many coins were created as spent\.$/);
  assert.equal(describeCoins([], asIs), "");
});

test("a change carries its sign, and a missing one is a dash", () => {
  assert.equal(changeText(1234), "+1,234 coins");
  assert.equal(changeText(-1234), "-1,234 coins");
  assert.equal(changeText(0), "0 coins");
  assert.equal(changeText(null), "\u2013");
});
