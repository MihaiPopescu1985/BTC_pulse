// The points of the band chart, and the tooltip that reads them.
//
// A point carries everything said about it: when the bucket starts, the band's
// count, and how many days the bucket covers. The
// tooltip then answers from the points it is handed.
//
// That is the whole reason this is a module. A tooltip that looks its answer
// up in a table built beside the series goes wrong the moment the series are
// redrawn at another level of detail and the table is not: every lookup misses
// except the days that happen to start one of the old buckets, so the tooltip
// appears on the first of the month and nowhere else. Points that describe
// themselves cannot drift from the chart that holds them.

// The count is what the chart plots, so it is where ECharts looks for a value.
const COUNT = 1;
const DAYS = 2;

const utcDay = (when) => new Date(when).toISOString().slice(0, 10);

/**
 * One band's points: `[time, count, days]` each.
 *
 * A logarithmic axis has no zero, so a bucket in which a band saw nothing is
 * left blank rather than drawn on the axis: the line breaks where the band
 * stops, which is the truth, where a point at zero would be a line pretending
 * to a value it cannot have.
 *
 * @param {Array<{date: string, counts: number[], days: number}>} buckets
 * @param {number} index which band
 * @param {{blankZero?: boolean}} options
 */
export function bandPoints(buckets, index, { blankZero = false } = {}) {
  return buckets.map((bucket) => [
    new Date(`${bucket.date}T00:00:00Z`).getTime(),
    blankZero && bucket.counts[index] === 0 ? null : bucket.counts[index],
    bucket.days,
  ]);
}

/**
 * The tooltip for the bucket under the pointer. ECharts hands one entry per
 * series; a band switched off in the legend is simply not among them.
 *
 * The date, the band and how many transactions were in it. Nothing else: a
 * share shown beside the count is a second measure the axis does not draw, and
 * two numbers per row, disagreeing about which is the big one, is what made
 * this hard to read. The period is in the first line, where the bucket is.
 *
 * @param {Array<{seriesName: string, value: number[]}>} params
 * @param {(value: number) => string} format for the counts
 */
export function bandsTooltip(params, format = String) {
  if (!params || params.length === 0) return "";
  const first = params[0].value;
  const days = first[DAYS];
  const head = `${utcDay(first[0])}${days > 1 ? ` + ${days - 1} days` : ""}`;
  // In the order echarts hands them, which is the order the bands are named
  // in, which is where their lines sit on the chart: the smallest band is the
  // most numerous and runs along the top, and 1000+ BTC runs along the bottom.
  // This used to be reversed, to read largest-value first. That is a true
  // ordering and it is not the one under the pointer, so a reader checking a
  // row against its line had to invert one of the two in their head.
  const rows = params.map((param) => {
    const count = param.value[COUNT];
    return `${param.seriesName}: <strong>${count === null ? "none" : format(count)}</strong>`;
  });
  return [head, ...rows].join("<br>");
}
