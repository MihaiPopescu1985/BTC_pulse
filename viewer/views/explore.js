// The computed feature series, any of them, picked by hand.
//
// This is the one view whose data is not published. It reads what the feature
// runners wrote, so on a static host it is absent until those features are
// computed here instead.

import {
  FEATURES_PATH,
  SWINGS_PATH,
  fetchText,
  parseFeatureCsv,
  parseSwingsCsv,
} from "../data.js";
import { CANDLESTICK_LABEL, hasCandlestick } from "../charts.js";

export const id = "explore";
export const label = "Features";
export const title = "Computed feature series";
export const description =
  "Every series in the feature file, searchable. The candlestick item is built from open/high/low/close, and the swing overlay sits on top of it.";
export const explorer = true;
export const defaultSelection = ["close"];
export const acceptsFile = true;
export const hasSwings = true;

export async function load() {
  const payload = parseFeatureCsv(await fetchText(FEATURES_PATH), FEATURES_PATH);
  // The overlay is an extra, so a missing swings file must not take the whole
  // view down with it.
  let swings = null;
  try {
    swings = parseSwingsCsv(await fetchText(SWINGS_PATH), SWINGS_PATH);
  } catch {
    swings = null;
  }
  return { payload, swings, source: FEATURES_PATH };
}

export function loadFromText(text, name) {
  return { payload: parseFeatureCsv(text, name), swings: null, source: name };
}

export function seriesNames(payload) {
  const names = Object.keys(payload.series);
  return hasCandlestick(payload) ? [CANDLESTICK_LABEL, ...names] : names;
}
