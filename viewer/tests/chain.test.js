import { test } from "node:test";
import assert from "node:assert/strict";

import { UNITS, chainIndicators } from "../features/chain.js";
import { UNITS as KNOWN } from "../features/units.js";

const day = (index, first = Date.UTC(2020, 0, 1)) =>
  new Date(first + index * 86400000).toISOString().slice(0, 10);
const days = (count, row) => Array.from({ length: count }, (_, index) => ({ date: day(index), ...row(index) }));

/** Every indicator by name, from files where only what a test is about varies. */
function computed({ count = 40, amount = () => 1, counts = () => [9, 1], coins = () => [1, 1],
  addresses = () => [5, 5], bitcoin = () => [1, 1], leave = {} } = {}) {
  const published = {
    amounts: days(count, (index) => ({ amount: amount(index) })),
    bands: { labels: ["small", "large"], rows: days(count, (index) => ({ counts: counts(index) })) },
    coins: days(count, (index) => ({ created: coins(index)[0], spent: coins(index)[1] })),
    addresses: days(count, (index) => ({ addresses: addresses(index), bitcoin: bitcoin(index) })),
    ...leave,
  };
  return Object.assign({}, ...chainIndicators(published).map((table) => table.series));
}
const near = (got, want) => assert.ok(Math.abs(got - want) < 1e-9, `${got} is not ${want}`);

test("every indicator says what it is in, and nothing else does", () => {
  assert.deepEqual(Object.keys(computed()), Object.keys(UNITS));
  for (const unit of Object.values(UNITS)) assert.ok(unit in KNOWN, unit);
});

test("a week is the seven days that end on a day, and the first is on the seventh", () => {
  const { amount_7: week } = computed({ amount: (index) => index });
  assert.ok(week.slice(0, 6).every((value) => value === null));
  assert.equal(week[6], 0 + 1 + 2 + 3 + 4 + 5 + 6);
  assert.equal(week[7], 28);
});

test("quiet weekends do not move a week's total", () => {
  const { transactions_7: week } = computed({ counts: (index) => (index % 7 > 4 ? [50, 0] : [90, 10]) });
  assert.deepEqual([...new Set(week.slice(6))], [600]);
});

test("the share of large transactions is the week's, and not the average of its days", () => {
  const { large_share_7: share } = computed({ count: 7, counts: (index) => (index === 0 ? [0, 10] : [90, 0]) });
  near(share[6], (100 * 10) / 550);
});

test("splitting is above zero, merging below, and as many of each is zero", () => {
  near(computed({ coins: () => [3, 1] }).splitting_7.at(-1), 50);
  near(computed({ coins: () => [1, 3] }).splitting_7.at(-1), -50);
  assert.equal(computed({ coins: () => [2, 2] }).splitting_7.at(-1), 0);
  // No coin was made and none was used, so there is nothing to compare.
  assert.equal(computed({ coins: () => [0, 0] }).splitting_7.at(-1), null);
});

test("what the largest hold is compared in points, thirty days apart", () => {
  const { large_held_change_30: change } = computed({ bitcoin: (index) => (index < 31 ? [66, 34] : [64, 36]) });
  assert.equal(change[29], null);
  near(change[30], 0);
  near(change[31], 2);
});

test("the number of addresses is compared in percent, all bands together", () => {
  const { addresses_change_30: change } = computed({ addresses: (index) => (index === 39 ? [6, 5] : [5, 5]) });
  near(change.at(-1), 10);
  assert.equal(change[29], null);
});

test("rows with days missing between them are not a week, nor a month", () => {
  const first = Date.UTC(2009, 0, 3);
  // The chain's own beginning: one day, five that are missing, and then every day.
  const dates = [day(0, first), ...Array.from({ length: 40 }, (_, index) => day(6 + index, first))];
  const [amounts, , , addresses] = chainIndicators({
    amounts: dates.map((date) => ({ date, amount: 1 })),
    bands: { rows: dates.map((date) => ({ date, counts: [1] })) },
    coins: dates.map((date) => ({ date, created: 1, spent: 1 })),
    addresses: dates.map((date) => ({ date, addresses: [1], bitcoin: [1] })),
  });
  assert.equal(amounts.series.amount_7[6], null, "seven rows, twelve days");
  assert.equal(amounts.series.amount_7[7], 7);
  assert.equal(addresses.series.addresses_change_30[30], null);
  assert.equal(addresses.series.addresses_change_30[31], 0);
});

test("a commit older than a file has the rest without it", () => {
  const without = computed({ leave: { coins: null, addresses: null } });
  assert.deepEqual(Object.keys(without), ["amount_7", "transactions_7", "large_share_7"]);
});
