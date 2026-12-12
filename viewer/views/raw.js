// The published daily files as plain series, for looking at one band or one
// total on its own rather than in the chart built for it.

import { DATASETS, fetchJson, readAmounts, readTxSize } from "../data.js";

export const id = "raw";
export const label = "Raw daily";
export const title = "Published daily files";
export const description =
  "The output totals and the band counts as individual series, straight from the published datasets.";
export const explorer = true;
export const defaultSelection = ["daily_amount"];
export const acceptsFile = false;
export const hasSwings = false;

/**
 * Both files on one date axis.
 *
 * The two are built from the same main chain and so hold the same days, but
 * they are joined on the union rather than assumed equal: a day missing from
 * one shows as a gap in that series instead of shifting the other.
 */
export function merge(amounts, txSize) {
  const days = new Set(amounts.map((row) => row.date));
  for (const row of txSize.rows) days.add(row.date);
  const dates = Array.from(days).sort();

  const amountByDate = new Map(amounts.map((row) => [row.date, row.amount]));
  const countsByDate = new Map(txSize.rows.map((row) => [row.date, row.counts]));

  const series = {
    daily_amount: dates.map((date) => (amountByDate.has(date) ? amountByDate.get(date) : null)),
  };
  txSize.labels.forEach((bandLabel, band) => {
    series[bandLabel] = dates.map((date) => {
      const counts = countsByDate.get(date);
      return counts ? counts[band] : null;
    });
  });
  return { dates, series };
}

export async function load() {
  const [amounts, txSize] = await Promise.all([
    fetchJson(DATASETS.amounts),
    fetchJson(DATASETS.txSize),
  ]);
  return {
    payload: merge(readAmounts(amounts), readTxSize(txSize)),
    swings: null,
    source: `${DATASETS.amounts} + ${DATASETS.txSize}`,
  };
}

export function seriesNames(payload) {
  return Object.keys(payload.series);
}
