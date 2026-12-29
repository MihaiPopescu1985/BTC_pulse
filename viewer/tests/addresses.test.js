import { test } from "node:test";
import assert from "node:assert/strict";

import { MEASURES, describeAddresses } from "../addresses.js";

const LABELS = ["0-1 BTC", "1000+ BTC"];
const day = (date) => `<${date}>`;
const row = (addresses, bitcoin) => ({ date: "2026-12-27", addresses, bitcoin });

test("the sentence says what the highest band holds of everything", () => {
  assert.equal(describeAddresses([row([9, 9], [1, 1]), row([5000, 2012], [2000, 1000])], LABELS, day),
    "At the end of <2026-12-27>, 2,012 addresses with 1000+ BTC held 33% of all bitcoin.");
});

test("one address and none are said as such", () => {
  assert.match(describeAddresses([row([1, 1], [1, 3])], LABELS, day), /, one address with 1000\+ BTC held 75%/);
  assert.match(describeAddresses([row([1, 0], [1, 0])], LABELS, day), /, no address held 1000\+ BTC\.$/);
  assert.equal(describeAddresses([], LABELS, day), "");
});

test("each measure reads its own half of a row and says its unit", () => {
  const one = row([5, 2], [1.5, 2000.25]);
  assert.deepEqual(MEASURES.number.counts(one), [5, 2]);
  assert.deepEqual(MEASURES.bitcoin.counts(one), [1.5, 2000.25]);
  assert.equal(MEASURES.number.text(34754427), "34,754,427");
  assert.equal(MEASURES.bitcoin.text(2000.25), "2,000 BTC");
});

test("an amount of bitcoin cannot be read as a thousand times itself", () => {
  assert.equal(MEASURES.bitcoin.text(44761.049), "44,761 BTC");
  assert.equal(MEASURES.bitcoin.text(7236833.5), "7,236,834 BTC");
  assert.equal(MEASURES.bitcoin.text(0.05), "0.05 BTC");
});
