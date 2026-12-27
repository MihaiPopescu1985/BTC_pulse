// Whether bitcoin was being split into more coins or merged into fewer.
//
// A payment uses up whole coins and makes new ones, so the coins a day created
// less the coins it spent is how many more there were at the end of it. One day
// goes either way for no reason, so the sentence is about a month of them.

import { compact } from "./plots.js";

export const MONTH = 30;

/** A day's change in the number of coins, with the sign it has. */
export const changeText = (change) => (Number.isFinite(change)
  ? `${change > 0 ? "+" : ""}${new Intl.NumberFormat("en-GB").format(change)} coins`
  : "\u2013");

/** What the last month of rows did, as a sentence, with the day spelled by `longDay`. */
export function describeCoins(rows, longDay) {
  const month = rows.slice(-MONTH);
  if (month.length === 0) return "";
  const change = month.reduce((sum, row) => sum + row.created - row.spent, 0);
  const period = `In the ${month.length} days to ${longDay(month.at(-1).date)}`;
  if (change === 0) return `${period}, as many coins were created as spent.`;
  const size = compact(Math.abs(change));
  return change > 0
    ? `${period}, ${size} more coins were created than spent: more splitting than merging.`
    : `${period}, ${size} more coins were spent than created: more merging than splitting.`;
}
