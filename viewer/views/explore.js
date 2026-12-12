// Every price feature, computed here from the published price dataset, with any
// of them picked by hand.

import { DATASETS, fetchJson, parseFeatureCsv, readPrice } from "../data.js";
import { CANDLESTICK_LABEL, hasCandlestick } from "../charts.js";
import { computeFeatures } from "../features/price.js";
import { detectSwings } from "../features/swings.js";

export const id = "explore";
export const label = "Features";
export const title = "Computed price features";
export const description =
  "Descriptive features worked out from the daily prices. The candlestick item is built from open/high/low/close, and the swing overlay sits on top of it.";
export const explorer = true;
export const defaultSelection = ["close"];
export const acceptsFile = true;
export const hasSwings = true;

export async function load() {
  const rows = readPrice(await fetchJson(DATASETS.price));
  return {
    payload: computeFeatures(rows),
    swings: detectSwings(rows).swings,
    source: `${DATASETS.price}, computed here`,
  };
}

/** A feature table from elsewhere, to look at or to compare against. */
export function loadFromText(text, name) {
  return { payload: parseFeatureCsv(text, name), swings: null, source: name };
}

export function seriesNames(payload) {
  const names = Object.keys(payload.series);
  return hasCandlestick(payload) ? [CANDLESTICK_LABEL, ...names] : names;
}
