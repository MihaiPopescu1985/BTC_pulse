// Grouping daily rows into coarser periods, so a stacked chart holds a few
// thousand points instead of fifty thousand.
//
// Spike 1.3 measured why this exists: a stack of eight bands at 52,384 points
// cost 193 ms a zoom step, five frames a second, and filtering the window did
// not help -- at a one-month view, with 240 points on screen, a step still cost
// 102 ms. The cost follows the points the series holds, not the points drawn,
// so the only lever is holding fewer.
//
// Counts are summed and divided once, never averaged. A band's share is its
// share of the period's transactions; averaging the daily shares would give a
// quiet Sunday the same weight as a busy Tuesday and quietly change what the
// chart means.

const MS_PER_DAY = 86400000;

/** The buckets a window of this many days should be drawn with. */
export function pickDetail(spanDays) {
  if (spanDays > 8 * 365) return "month";
  if (spanDays > 2 * 365) return "week";
  return "day";
}

const ms = (date) => new Date(`${date}T00:00:00Z`).getTime();

const KEY = {
  day: (date) => date,
  // Weeks are counted from the first row rather than from the calendar, so the
  // leftmost bucket is a whole week instead of whatever remained of one.
  week: (date, first) => Math.floor((ms(date) - first) / (7 * MS_PER_DAY)),
  month: (date) => date.slice(0, 7),
};

/**
 * Daily rows of counts, grouped. Each bucket keeps the first day it covers as
 * its date, which is where it is plotted.
 *
 * @param {Array<{date: string, counts: number[]}>} rows in ascending day order
 * @param {"day"|"week"|"month"} detail
 * @returns {Array<{date: string, counts: number[], days: number}>}
 */
export function bucketCounts(rows, detail) {
  if (rows.length === 0) return [];
  const key = KEY[detail];
  if (!key) throw new Error(`no detail "${detail}"`);
  const first = ms(rows[0].date);
  const buckets = new Map();
  for (const row of rows) {
    const id = key(row.date, first);
    let bucket = buckets.get(id);
    if (!bucket) {
      bucket = { date: row.date, counts: row.counts.map(() => 0), days: 0 };
      buckets.set(id, bucket);
    }
    row.counts.forEach((count, index) => { bucket.counts[index] += count; });
    bucket.days += 1;
  }
  return [...buckets.values()];
}

/**
 * Daily rows of balances, one for each period: that of its last day.
 *
 * What is held at the end of a day is not added up over a month, the way what
 * happened in it is. So a period is its last day, and is plotted there.
 *
 * @returns {Array<{date: string, counts: number[], days: number}>}
 */
export function bucketEnds(rows, detail) {
  if (rows.length === 0) return [];
  const key = KEY[detail];
  if (!key) throw new Error(`no detail "${detail}"`);
  const first = ms(rows[0].date);
  const ends = new Map();
  for (const row of rows) ends.set(key(row.date, first), { ...row, days: 1 });
  return [...ends.values()];
}

/** How many points a stack of this many series would hold at this detail. */
export function pointsFor(buckets, seriesCount) {
  return buckets.length * seriesCount;
}
