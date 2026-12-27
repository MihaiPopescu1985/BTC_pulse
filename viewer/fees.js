// Whether a day's fee rate was high or low, said against the year before it.
//
// A rate on its own answers nothing: 5 sat/vB is dear in one year and cheap in
// another. So the sentence compares the newest finished day with the days
// before it, and leaves the reader to decide what is expensive.

import { precise } from "./plots.js";

export const YEAR = 365;

/** A rate as a reader would check it, or a dash where there is none. */
export const rateText = (rate) => (Number.isFinite(rate) ? `${precise(rate)} sat/vB` : "\u2013");

/**
 * How the last row compares with up to a year of rows before it.
 *
 * Days without a median are left out: nothing on them could pay a fee, which
 * is not the same as paying nothing.
 *
 * @param {Array<{date: string, medianRate: number|null}>} rows finished days
 * @returns {{date, rate, days, lower, higher}|null} how many of the days
 *   before had a lower rate and how many a higher one
 */
export function compareWithYear(rows) {
  const rated = rows.filter((row) => row.medianRate !== null);
  const last = rated.at(-1);
  if (!last) return null;
  const before = rated.slice(-(YEAR + 1), -1);
  return {
    date: last.date,
    rate: last.medianRate,
    days: before.length,
    lower: before.filter((row) => row.medianRate < last.medianRate).length,
    higher: before.filter((row) => row.medianRate > last.medianRate).length,
  };
}

/** The comparison as a sentence, with the day spelled by `longDay`. */
export function describeFees(rows, longDay) {
  const seen = compareWithYear(rows);
  if (seen === null) return "";
  const paid = `On ${longDay(seen.date)}, half of the transactions paid ${rateText(seen.rate)} or less.`;
  if (seen.days === 0) return paid;
  const [word, count] = seen.higher >= seen.lower
    ? ["lower", seen.higher] : ["higher", seen.lower];
  // Rounded down, so that "all" is said only when it is all of them.
  const share = count === seen.days
    ? `all of the ${seen.days} days` : `${Math.floor((100 * count) / seen.days)}% of the ${seen.days} days`;
  return `${paid} That is ${word} than on ${share} before it.`;
}
