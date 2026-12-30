// Series that are no longer in the explorer's list, and still drawn from a link.
//
// Each of them repeated something in the list, or answered no question of its
// own. A shared link names the series it draws, and a link somebody saved goes
// on showing what it showed, so they are still computed.
//
// Beside each is the series in the list that it is most like, or null where
// none is alike enough to be offered in its place. "Alike" was measured, in the
// article the explorer links to: 0.7 or more, on all the days and in both halves.

/** @type {Record<string, string|null>} */
export const RETIRED = {
  close_in_range: "r1",
  body_to_range_ratio: "r1",
  candle_body: "r1",
  return_accel: "r1",
  candle_range: "day_range",
  true_range: "day_range",
  relative_volume_20: "relative_volume_21",
  volume_log1p: "volume",
  volume_z: "volume",

  TS_20: "change_30",
  TS_50: "change_30",
  RVR_20: "change_30",
  RVR_50: "change_30",
  LR_20: "change_30",
  LR_50: "change_30",
  dist_from_mean_vol_units: "change_30",
  // It was the first measure of "Are the falls wilder than the rises?", and
  // says mostly which way the price went.
  falls_share_21: "change_30",
  TS_200: "change_200",
  RVR_200: "change_200",
  LR_200: "change_200",
  band_pos: "from_high_365",
  R_3: null,
  R_7: null,
  R_14: null,
  time_since_local_high: null,
  time_since_local_low: null,

  ER_20: "ER_21",
  ER_50: null,
  ER_200: null,

  vol_20: "vol_21",
  ewma_vol: "vol_21",
  parkinson_vol: "vol_21",
  garman_klass_vol: "vol_21",
  upside_semi_vol: "vol_21",
  downside_semi_vol: "vol_21",
  atr_pct: "vol_21",
  atr: null,
  band_w: null,

  run_length_up: "run_length",
  run_length_down: "run_length",
  run_magnitude_up: "run_length",
  run_magnitude_down: "run_length",
  switch_rate_50: "switch_rate_49",

  ONCHAIN_AMOUNT_TOTAL: "daily_amount",
  ONCHAIN_AMOUNT_LOG: "daily_amount",
  ONCHAIN_VOL_Z: "daily_amount",
  ONCHAIN_TX_WHALE: "1000+ BTC",
  ONCHAIN_WHALE_SHARE: "1000+ BTC",
  ONCHAIN_WHALE_SHARE_Z: "1000+ BTC",
  ONCHAIN_TX_MID: "100-1000 BTC",
  ONCHAIN_DOMINANCE: "100-1000 BTC",
  ONCHAIN_DOM_Z: "100-1000 BTC",
  ONCHAIN_TX_SMALL: null,
  ONCHAIN_AMOUNT_PCT: null,
  ONCHAIN_WHALE_TX_PCT: null,
  ONCHAIN_DOM_PCT: null,
};

export const isRetired = (name) => Object.hasOwn(RETIRED, name);

/**
 * What to say about the ones a chart draws, or an empty string for none.
 *
 * @param {string[]} names  what is drawn
 * @param {(name: string) => boolean} offered  whether the list has a name: the
 *   value bands are named by the dataset and not here
 */
export function retiredSays(names, offered) {
  const gone = names.filter(isRetired);
  if (gone.length === 0) return "";
  const near = gone.filter((name) => RETIRED[name] !== null && offered(RETIRED[name]))
    .map((name) => `${RETIRED[name]} for ${name}`);
  return `Not in the list any more: ${gone.join(", ")}. A saved link still draws what it names.`
    + (near.length > 0 ? ` The most alike in the list: ${near.join(", ")}.` : "");
}
