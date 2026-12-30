// Descriptive features from the two on-chain datasets.
//
// The published files say how much moved and in what sizes. These describe the
// shape of that: how concentrated the day's activity was in large transactions,
// and how unusual the day was against the preceding year.
//
// Descriptive only. Nothing here is a signal.

export const CONFIG = {
  // A year, so a z-score says "unusual lately" rather than "unusual ever".
  zWindow: 365,
  // Two bands count as large by default. The alternative is to take only the
  // last, which is three orders of magnitude narrower.
  whaleBands: 1,
};

export const FEATURES = [
  "ONCHAIN_AMOUNT_TOTAL",
  "ONCHAIN_AMOUNT_LOG",
  "ONCHAIN_TX_WHALE",
  "ONCHAIN_TX_MID",
  "ONCHAIN_TX_SMALL",
  "ONCHAIN_WHALE_SHARE",
  "ONCHAIN_DOMINANCE",
  "ONCHAIN_VOL_Z",
  "ONCHAIN_DOM_Z",
  "ONCHAIN_WHALE_SHARE_Z",
  "ONCHAIN_AMOUNT_PCT",
  "ONCHAIN_WHALE_TX_PCT",
  "ONCHAIN_DOM_PCT",
];

/**
 * What each of these is in, read off the computation below.
 *
 * The amounts file is bitcoin moved and the bands file is transactions
 * counted, so the two halves of this table are in different things and only
 * the derived shares and scores are comparable across them.
 */
export const UNITS = {
  ONCHAIN_AMOUNT_TOTAL: "btc",
  ONCHAIN_AMOUNT_LOG: "log_btc",
  ONCHAIN_TX_WHALE: "transactions",
  ONCHAIN_TX_MID: "transactions",
  ONCHAIN_TX_SMALL: "transactions",
  // Large over all of them, so a share; large and medium over small, which is
  // not bounded and keeps climbing as small transactions thin out.
  ONCHAIN_WHALE_SHARE: "small_share",
  ONCHAIN_DOMINANCE: "ratio",
  ONCHAIN_VOL_Z: "sd",
  ONCHAIN_DOM_Z: "sd",
  ONCHAIN_WHALE_SHARE_Z: "sd",
  ONCHAIN_AMOUNT_PCT: "change",
  ONCHAIN_WHALE_TX_PCT: "change",
  ONCHAIN_DOM_PCT: "change",
};

/**
 * A z-score over a trailing window that tolerates gaps.
 *
 * Unlike the price features, this one does not need the whole window: on-chain
 * history has days that are missing rather than zero, and refusing to score a
 * year because one day is absent would lose most of the series. It needs a
 * fifth of the window, or ten days, whichever is larger -- below that a mean
 * and a spread are not worth quoting.
 *
 * The spread is a sample standard deviation, and a window that does not vary at
 * all scores zero rather than dividing by nothing.
 *
 * The window is read where it lies, and the days that are absent are skipped
 * in passing. Copying each window out and filtering it would allocate two
 * arrays a day, and a year-wide window over nine thousand days spends longer
 * building them than measuring them.
 */
export function rollingZScore(values, window) {
  const minimum = Math.max(10, Math.floor(window / 5));
  const absent = (item) => item === null || !Number.isFinite(item);
  return values.map((value, index) => {
    if (index + 1 < window) return null;
    if (absent(value)) return null;
    const start = index + 1 - window;
    let present = 0;
    let total = 0;
    for (let at = start; at <= index; at += 1) {
      if (absent(values[at])) continue;
      present += 1;
      total += values[at];
    }
    if (present < minimum) return null;
    const mean = total / present;
    let squares = 0;
    for (let at = start; at <= index; at += 1) {
      if (absent(values[at])) continue;
      squares += (values[at] - mean) ** 2;
    }
    const variance = squares / Math.max(1, present - 1);
    if (!(variance > 0)) return 0;
    return (value - mean) / Math.sqrt(variance);
  });
}

/**
 * Day-on-day change, measured against the last day that had a value.
 *
 * A gap does not become a change: the previous value is held until a real one
 * replaces it, so the day after a gap is compared with the day before it rather
 * than reported as a jump from nothing.
 */
export function percentChange(values) {
  const out = new Array(values.length).fill(null);
  let previous = null;
  values.forEach((value, index) => {
    if (value === null || !Number.isFinite(value)) return;
    if (previous !== null && previous !== 0) out[index] = value / previous - 1;
    previous = value;
  });
  return out;
}

const logOrNull = (value) => (value !== null && value > 0 ? Math.log(value) : null);

/**
 * @param {Array<{date: string, amount: number}>} amounts
 * @param {{labels: string[], rows: Array<{date: string, counts: number[]}>}} txSize
 * @returns {{dates: string[], series: Record<string, (number|null)[]>}}
 */
export function computeOnchainFeatures(amounts, txSize, config = CONFIG) {
  const days = new Set(amounts.map((row) => row.date));
  for (const row of txSize.rows) days.add(row.date);
  const dates = Array.from(days).sort();

  const amountByDate = new Map(amounts.map((row) => [row.date, row.amount]));
  const countsByDate = new Map(txSize.rows.map((row) => [row.date, row.counts]));

  const total = dates.map((date) =>
    amountByDate.has(date) ? amountByDate.get(date) : null,
  );
  const amountLog = total.map(logOrNull);

  const whale = [];
  const mid = [];
  const small = [];
  for (const date of dates) {
    const counts = countsByDate.get(date);
    if (!counts || counts.length < 2) {
      whale.push(null);
      mid.push(null);
      small.push(null);
      continue;
    }
    const split = counts.length - config.whaleBands;
    whale.push(counts.slice(split).reduce((sum, value) => sum + value, 0));
    mid.push(counts[split - 1]);
    small.push(counts.slice(0, split - 1).reduce((sum, value) => sum + value, 0));
  }

  const share = [];
  const dominance = [];
  for (let index = 0; index < dates.length; index += 1) {
    if (whale[index] === null || mid[index] === null || small[index] === null) {
      share.push(null);
      dominance.push(null);
      continue;
    }
    const all = whale[index] + mid[index] + small[index];
    share.push(all > 0 ? whale[index] / all : null);
    // Large and medium against small: a ratio rather than a share, so it keeps
    // rising when small transactions thin out.
    dominance.push(small[index] > 0 ? (whale[index] + mid[index]) / small[index] : null);
  }

  return {
    dates,
    series: {
      ONCHAIN_AMOUNT_TOTAL: total,
      ONCHAIN_AMOUNT_LOG: amountLog,
      ONCHAIN_TX_WHALE: whale,
      ONCHAIN_TX_MID: mid,
      ONCHAIN_TX_SMALL: small,
      ONCHAIN_WHALE_SHARE: share,
      ONCHAIN_DOMINANCE: dominance,
      ONCHAIN_VOL_Z: rollingZScore(amountLog, config.zWindow),
      ONCHAIN_DOM_Z: rollingZScore(dominance.map(logOrNull), config.zWindow),
      ONCHAIN_WHALE_SHARE_Z: rollingZScore(share, config.zWindow),
      ONCHAIN_AMOUNT_PCT: percentChange(total),
      ONCHAIN_WHALE_TX_PCT: percentChange(whale),
      ONCHAIN_DOM_PCT: percentChange(dominance),
    },
  };
}
