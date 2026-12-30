import { test } from "node:test";
import assert from "node:assert/strict";

import { describeFees, newestAgainstYear, rateText } from "../fees.js";
import { YEAR } from "../features/past.js";

const rows = (...rates) => rates.map((medianRate, index) => ({
  date: new Date(Date.UTC(2024, 0, 1 + index)).toISOString().slice(0, 10), medianRate,
}));
const asIs = (day) => day;

test("a day is compared with the year before it and with nothing older", () => {
  const seen = newestAgainstYear(rows(...Array(10).fill(9), ...Array(YEAR).fill(1), 5));
  assert.equal(seen.days, YEAR);
  assert.equal(seen.lower, YEAR);
  assert.equal(seen.higher, 0, "the ten dear days are more than a year back");
});

test("days that could pay no fee are neither cheap nor dear", () => {
  const seen = newestAgainstYear(rows(null, 2, null, 1, null));
  assert.deepEqual([seen.rate, seen.days, seen.higher], [1, 1, 1]);
});

test("the sentence says lower or higher, whichever holds for more days", () => {
  assert.match(describeFees(rows(3, 3, 1, 2), asIs), /lower than on 66% of the 3 days before it/);
  assert.match(describeFees(rows(1, 1, 3, 2), asIs), /higher than on 66% of the 3 days/);
});

test("all is said only when it is all of them", () => {
  assert.match(describeFees(rows(...Array(YEAR - 1).fill(1), 9, 5), asIs), /higher than on 99% of/);
  assert.match(describeFees(rows(1, 1, 5), asIs), /higher than on all of the 2 days/);
});

test("with nothing before it a day is stated and not compared", () => {
  assert.equal(describeFees(rows(2), asIs),
    "On 2024-01-01, half of the transactions paid 2 sat/vB or less.");
  assert.equal(describeFees(rows(null), asIs), "");
});

test("a rate that is not there is a dash, and zero is a rate", () => {
  assert.equal(rateText(null), "\u2013");
  assert.equal(rateText(0), "0 sat/vB");
});
