// The on-chain day: what the published files say, and what follows from them.
//
// Both in one list on purpose. The published counts and the shape measures
// derived from them answer the same questions about a day, and keeping them
// apart would mean two tabs showing one subject.

import { DATASETS, fetchJson, readAmounts, readTxSize } from "../data.js";
import { computeOnchainFeatures } from "../features/onchain.js";

export const id = "onchain";
export const label = "On-chain";
export const title = "On-chain activity";
export const description =
  "The published output totals and band counts, with the concentration and z-score measures computed from them.";
export const explorer = true;
export const defaultSelection = ["daily_amount"];
export const acceptsFile = false;
export const hasSwings = false;

/**
 * The published numbers and the computed ones on one date axis.
 *
 * The two published files are built from the same main chain and so hold the
 * same days, but they are joined on the union rather than assumed equal: a day
 * missing from one shows as a gap in that series instead of shifting the other.
 */
export function merge(amounts, txSize, derived) {
  const days = new Set(amounts.map((row) => row.date));
  for (const row of txSize.rows) days.add(row.date);
  for (const day of derived.dates) days.add(day);
  const dates = Array.from(days).sort();

  const amountByDate = new Map(amounts.map((row) => [row.date, row.amount]));
  const countsByDate = new Map(txSize.rows.map((row) => [row.date, row.counts]));
  const derivedAt = new Map(derived.dates.map((day, index) => [day, index]));

  const series = {
    daily_amount: dates.map((date) => (amountByDate.has(date) ? amountByDate.get(date) : null)),
  };
  txSize.labels.forEach((bandLabel, band) => {
    series[bandLabel] = dates.map((date) => {
      const counts = countsByDate.get(date);
      return counts ? counts[band] : null;
    });
  });
  for (const [name, values] of Object.entries(derived.series)) {
    series[name] = dates.map((date) => {
      const index = derivedAt.get(date);
      return index === undefined ? null : values[index];
    });
  }
  return { dates, series };
}

export async function load() {
  const [amountsPayload, txSizePayload] = await Promise.all([
    fetchJson(DATASETS.amounts),
    fetchJson(DATASETS.txSize),
  ]);
  const amounts = readAmounts(amountsPayload);
  const txSize = readTxSize(txSizePayload);
  return {
    payload: merge(amounts, txSize, computeOnchainFeatures(amounts, txSize)),
    swings: null,
    source: `${DATASETS.amounts} + ${DATASETS.txSize}, with features computed here`,
  };
}

export function seriesNames(payload) {
  return Object.keys(payload.series);
}
