import { test } from "node:test";
import assert from "node:assert/strict";

import { FEATURES as CHAIN_FEATURES } from "../features/onchain.js";
import { UNITS as CHAIN } from "../features/chain.js";
import { FEATURES } from "../features/price.js";
import { QUESTIONS } from "../features/questions.js";
import { RETIRED, isRetired, retiredSays } from "../features/retired.js";

test("what left the list is still computed, and answers no question", () => {
  const computed = new Set([...FEATURES, ...CHAIN_FEATURES]);
  for (const name of Object.keys(RETIRED)) {
    assert.ok(computed.has(name), name);
    assert.ok(!Object.hasOwn(QUESTIONS, name), name);
  }
});

test("what is offered in its place is in the list", () => {
  const inList = new Set([...FEATURES, ...Object.keys(CHAIN), "daily_amount", "100-1000 BTC", "1000+ BTC"]);
  for (const [name, instead] of Object.entries(RETIRED)) {
    if (instead === null) continue;
    assert.ok(inList.has(instead) && !isRetired(instead), `${instead} for ${name}`);
  }
});

test("the list keeps the indicators and the data, and nothing else", () => {
  const kept = [...FEATURES, ...CHAIN_FEATURES].filter((name) => !isRetired(name) && !Object.hasOwn(QUESTIONS, name));
  assert.deepEqual(kept, ["open", "high", "low", "close", "volume",
    "sma_5", "sma_10", "sma_20", "sma_30", "band_hi", "band_lo"]);
});

test("nothing is said where nothing left, or where the data lacks the other", () => {
  assert.equal(retiredSays(["close"], () => true), "");
  assert.ok(!retiredSays(["ONCHAIN_TX_WHALE"], () => false).includes("1000+ BTC"));
});
