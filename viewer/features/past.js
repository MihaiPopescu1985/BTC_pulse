// A day against the year before it.
//
// A value on its own says little: a fee of 5 sat/vB is dear in one year and
// cheap in another. On what share of the days before it the value was lower
// says as much for any series, whatever it is in, and can be read without
// knowing what is ordinary for it.
//
// Only days before the one compared are used, so what a chart says about a day
// is what could have been said when that day ended.

import { rolling } from "./series.js";

/** The days before it that a day is compared with. */
export const YEAR = 365;

/** How many values in `start` up to `end`, `end` left out, are below and above
 * this one. Gaps are skipped and not counted. */
function count(values, start, end, value) {
  let days = 0;
  let lower = 0;
  let higher = 0;
  for (let index = start; index < end; index += 1) {
    const other = values[index];
    if (other === null) continue;
    days += 1;
    if (other < value) lower += 1;
    else if (other > value) higher += 1;
  }
  return { days, lower, higher };
}

/**
 * How one day compares with the year before it, or with what there is of it.
 *
 * `days` says how many there were to compare with, and whoever states the
 * result has to say it too: lower than all of three days is not much.
 *
 * @param {(number|null)[]} values one for each day, in order
 * @param {number} index the day compared
 * @returns {{days: number, lower: number, higher: number}|null} null on a gap
 */
export function comparedWithYear(values, index) {
  const value = values[index] ?? null;
  if (value === null) return null;
  return count(values, Math.max(0, index - YEAR), index, value);
}

/**
 * For every day, on what share of the year before it the value was lower, in
 * percent.
 *
 * A day with the same value counts half, so a series that never moves is at 50
 * and not at either end. A day without a whole year before it is a gap: a
 * share of whatever happened to be there would move with how much that was.
 */
export function shareOfYearBelow(values) {
  return rolling(values, YEAR + 1, (series, start, end) => {
    const { days, lower, higher } = count(series, start, end, series[end]);
    return (100 * (lower + (days - lower - higher) / 2)) / days;
  });
}

/**
 * A table of the same days with the named series as shares of the year before,
 * all of them in one unit and so on one scale.
 *
 * Only the named ones, because a table holds a hundred and a chart draws a few.
 */
export function againstYear(table, names) {
  return {
    dates: table.dates,
    series: Object.fromEntries(names.map((name) => [name, shareOfYearBelow(table.series[name])])),
    units: Object.fromEntries(names.map((name) => [name, "year_share"])),
  };
}
