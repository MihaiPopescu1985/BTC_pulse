// The points of the stacked band chart, and the tooltip that reads them.
//
// A point carries everything said about it: when the bucket starts, the band's
// share, the count that share is of, and how many days the bucket covers. The
// tooltip then answers from the points it is handed.
//
// That is the whole reason this is a module. A tooltip that looks its answer
// up in a table built beside the series goes wrong the moment the series are
// redrawn at another level of detail and the table is not: every lookup misses
// except the days that happen to start one of the old buckets, so the tooltip
// appears on the first of the month and nowhere else. Points that describe
// themselves cannot drift from the chart that holds them.

const SHARE = 1;
const COUNT = 2;
const DAYS = 3;

const utcDay = (when) => new Date(when).toISOString().slice(0, 10);

/**
 * One band's points: `[time, share, count, days]` each.
 *
 * @param {Array<{date: string, counts: number[], days: number}>} buckets
 * @param {number[][]} shares the same buckets as percentages, row for row
 * @param {number} index which band
 */
export function bandPoints(buckets, shares, index) {
  return buckets.map((bucket, row) => [
    new Date(`${bucket.date}T00:00:00Z`).getTime(),
    shares[row][index],
    bucket.counts[index],
    bucket.days,
  ]);
}

/**
 * The tooltip for the bucket under the pointer. ECharts hands one entry per
 * series; a band switched off in the legend is simply not among them.
 *
 * Both numbers are shown. A bare 0.0559 reads as a count of transactions,
 * which is what it is a share of, and the period is what makes either of them
 * mean anything.
 *
 * @param {Array<{seriesName: string, value: number[]}>} params
 * @param {(value: number) => string} format for the counts
 */
export function bandsTooltip(params, format = String) {
  if (!params || params.length === 0) return "";
  const first = params[0].value;
  const days = first[DAYS];
  const head = `${utcDay(first[0])}${days > 1 ? ` + ${days - 1} days` : ""}`;
  // Reversed, so the bands read in the order they are stacked: the topmost
  // area is the topmost line.
  const rows = params.map((param) =>
    `${param.seriesName}: <strong>${param.value[SHARE].toFixed(1)}%</strong>` +
    ` (${format(param.value[COUNT])})`).reverse();
  return [head, ...rows].join("<br>");
}
