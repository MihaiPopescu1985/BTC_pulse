// Swings, by a ZigZag whose reversal threshold moves with volatility.
//
// A fixed percentage threshold either floods a volatile stretch with swings or
// finds none in a calm one. The threshold here is a multiple of that day's ATR
// as a fraction of price, so what counts as a reversal is measured against how
// much the market has been moving lately.
//
// A swing is only recorded once the move against it is large enough to confirm
// that the extreme has passed. So the last stretch of the series is never a
// swing: its extreme may not have happened yet.

import { EPS, clipLower, map2, rollingMean, shift } from "./series.js";

export const CONFIG = {
  atrWindow: 14,
  // How many ATRs the price has to retrace before the extreme behind it counts
  // as a pivot.
  reversalK: 1.5,
};

const MS_PER_DAY = 86400000;

function trueRange(high, low, close) {
  const previous = shift(close, 1);
  return high.map((_, index) => {
    const range = high[index] - low[index];
    if (previous[index] === null) return range;
    return Math.max(
      range,
      Math.abs(high[index] - previous[index]),
      Math.abs(low[index] - previous[index]),
    );
  });
}

/** The average true range as a fraction of the close. */
export function atrPercent(rows, atrWindow) {
  const high = rows.map((row) => row.high);
  const low = rows.map((row) => row.low);
  const close = rows.map((row) => row.close);
  const atr = rollingMean(trueRange(high, low, close), atrWindow);
  return map2(atr, clipLower(close, EPS), (a, b) => a / b);
}

function wholeDaysBetween(startDate, endDate) {
  return Math.round((Date.parse(`${endDate}T00:00:00Z`) - Date.parse(`${startDate}T00:00:00Z`)) / MS_PER_DAY);
}

/**
 * Find the swings in a run of OHLC rows.
 *
 * @param {Array<{date: string, high: number, low: number, close: number}>} rows in date order
 * @returns {{swings: Array<object>, from: string, to: string}} the swings, and the
 *   range of dates actually searched, which starts once the ATR exists.
 */
export function detectSwings(rows, config = CONFIG) {
  const atr = atrPercent(rows, config.atrWindow);
  // Days before the ATR window has filled have no threshold to compare against.
  const usable = rows.filter((_, index) => atr[index] !== null);
  const thresholds = atr.filter((value) => value !== null);
  if (usable.length < 3) {
    throw new Error("Not enough ATR-valid rows to detect swings.");
  }

  const swings = [];
  let pivotAt = 0;
  let pivotPrice = usable[0].close;
  let direction = 0;
  let extremeAt = 0;
  let extremePrice = usable[0].close;

  const record = (name) => {
    const start = usable[pivotAt].date;
    const end = usable[extremeAt].date;
    swings.push({
      start_date: start,
      end_date: end,
      direction: name,
      amplitude_pct: extremePrice / pivotPrice - 1,
      duration_days: wholeDaysBetween(start, end),
    });
  };

  for (let i = 1; i < usable.length; i += 1) {
    const { high, low } = usable[i];
    const threshold = config.reversalK * thresholds[i];

    if (direction === 0) {
      // No direction yet: whichever way moves far enough first sets it, and a
      // day that moves far enough both ways goes to the larger move.
      const up = high / pivotPrice - 1;
      const down = low / pivotPrice - 1;
      if (up >= threshold && up >= Math.abs(down)) {
        direction = 1;
        extremeAt = i;
        extremePrice = high;
      } else if (Math.abs(down) >= threshold) {
        direction = -1;
        extremeAt = i;
        extremePrice = low;
      }
      continue;
    }

    if (direction === 1) {
      if (high >= extremePrice) {
        // Still climbing, so there is nothing to confirm yet.
        extremeAt = i;
        extremePrice = high;
        continue;
      }
      if (1 - low / extremePrice >= threshold) {
        record("up");
        pivotAt = extremeAt;
        pivotPrice = extremePrice;
        direction = -1;
        extremeAt = i;
        extremePrice = low;
      }
      continue;
    }

    if (low <= extremePrice) {
      extremeAt = i;
      extremePrice = low;
      continue;
    }
    if (high / extremePrice - 1 >= threshold) {
      record("down");
      pivotAt = extremeAt;
      pivotPrice = extremePrice;
      direction = 1;
      extremeAt = i;
      extremePrice = high;
    }
  }

  return {
    swings,
    from: usable[0].date,
    to: usable[usable.length - 1].date,
  };
}
