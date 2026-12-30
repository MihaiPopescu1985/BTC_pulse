// The descriptive OHLCV features, computed from the published price dataset.
//
// Descriptive only: these say what the market has done, not what it will do.
// There is no regime inference, no probability and no score here.
//
// Every series is as long as the input and begins with gaps until its window
// has filled, so all of them share one date axis and a chart can mix any of
// them without aligning anything.

import {
  EPS,
  clip01,
  clipLower,
  diff,
  ewmMean,
  fillGaps,
  finiteOnly,
  forwardFill,
  map1,
  map2,
  rolling,
  rollingAgeOfExtreme,
  rollingMax,
  rollingMean,
  rollingMin,
  rollingSlope,
  rollingStd,
  rollingSum,
  shift,
  sign,
} from "./series.js";

export const CONFIG = {
  returnFast: 3,
  returnMid: 7,
  returnSlow: 14,
  trendShort: 20,
  trendMid: 50,
  trendLong: 200,
  volatility: 20,
  atr: 14,
  band: 100,
  switching: 50,
  volume: 20,
  equilibrium: 50,
  localExtrema: 50,
  // Plain averages of the close, in dollars. Every other window here feeds
  // something normalised; these are the price itself, smoothed, which is what
  // a reader draws under a candle to see where it sits.
  smaWindows: [5, 10, 20, 30],
  // Two years: long enough that a volume z-score reflects the current regime
  // rather than the whole history.
  adapt: 365 * 2,
  ewmaSpan: 20,
  // Whole weeks. Weekends are quieter than weekdays, and twenty days hold
  // sometimes five weekend days and sometimes six, so a window of twenty moves
  // when nothing has happened.
  weeks: 21,
  weeksSwitching: 49,
  // A month, the longer run and a year: these are part of what is asked, and
  // not a length that could be better or worse.
  month: 30,
  longRun: 200,
  year: 365,
};

/** The averages of the close, named for their windows. */
export const SMA = CONFIG.smaWindows.map((window) => `sma_${window}`);

export const FEATURES = [
  "open",
  "high",
  "low",
  "close",
  "volume",
  ...SMA,
  "r1",
  "R_3",
  "R_7",
  "R_14",
  "TS_20",
  "TS_50",
  "TS_200",
  "LR_20",
  "LR_50",
  "LR_200",
  "ER_20",
  "ER_50",
  "ER_200",
  "RVR_20",
  "RVR_50",
  "RVR_200",
  "vol_20",
  "true_range",
  "atr",
  "atr_pct",
  "parkinson_vol",
  "garman_klass_vol",
  "ewma_vol",
  "upside_semi_vol",
  "downside_semi_vol",
  "band_hi",
  "band_lo",
  "band_w",
  "band_pos",
  "dist_from_mean_vol_units",
  "candle_body",
  "candle_range",
  "body_to_range_ratio",
  "upper_wick_ratio",
  "lower_wick_ratio",
  "close_in_range",
  "volume_log1p",
  "relative_volume_20",
  "volume_z",
  "switch_rate_50",
  "run_length_up",
  "run_length_down",
  "run_magnitude_up",
  "run_magnitude_down",
  "return_accel",
  "time_since_local_high",
  "time_since_local_low",
  "day_range",
  "change_30",
  "change_200",
  "from_high_365",
  "vol_21",
  "falls_share_21",
  "ER_21",
  "switch_rate_49",
  "run_length",
  "relative_volume_21",
  "wild_falls_21",
];

/**
 * What each feature is in, read off the formula above it rather than its name.
 *
 * Division is what makes this worth writing down. `atr` is a span of price and
 * `atr_pct` is that span over the close; `candle_range` is dollars and
 * `body_to_range_ratio` is one span over another. Nothing in the names says
 * which, and a chart that prints both on one axis is drawing two different
 * things.
 *
 * The close is in USDT because that is the pair the dataset is built from, and
 * `volume` is the base asset of that pair, so it counts bitcoin and not money.
 */
export const UNITS = {
  open: "usdt",
  high: "usdt",
  low: "usdt",
  close: "usdt",
  volume: "btc",
  ...Object.fromEntries(SMA.map((name) => [name, "usdt"])),

  // Differences of the log close: a log return over one day and over three,
  // seven and fourteen.
  r1: "log_return",
  R_3: "log_return",
  R_7: "log_return",
  R_14: "log_return",

  // Each of these divides a move by a spread of the same returns, so the
  // return cancels and what is left is a count of standard deviations.
  TS_20: "sd",
  TS_50: "sd",
  TS_200: "sd",
  LR_20: "sd",
  LR_50: "sd",
  LR_200: "sd",
  RVR_20: "sd",
  RVR_50: "sd",
  RVR_200: "sd",
  // Distance travelled over distance covered: both are sums of the same
  // absolute log moves, so this one lands between 0 and 1.
  ER_20: "share",
  ER_50: "share",
  ER_200: "share",

  vol_20: "volatility",
  parkinson_vol: "range_volatility",
  garman_klass_vol: "range_volatility",
  ewma_vol: "volatility",
  upside_semi_vol: "semi_volatility",
  downside_semi_vol: "semi_volatility",

  true_range: "usdt",
  atr: "usdt",
  atr_pct: "fraction_of_price",

  band_hi: "usdt",
  band_lo: "usdt",
  band_w: "fraction_of_price",
  band_pos: "share",
  dist_from_mean_vol_units: "sd",

  candle_body: "usdt",
  candle_range: "usdt",
  // Signed, the body being close minus open: a down day is below zero.
  body_to_range_ratio: "signed_share",
  upper_wick_ratio: "share",
  lower_wick_ratio: "share",
  close_in_range: "share",

  volume_log1p: "log_btc",
  relative_volume_20: "ratio",
  volume_z: "sd",

  // A mean of ones and zeros over fifty days, so a share of days.
  switch_rate_50: "share",
  run_length_up: "days",
  run_length_down: "days",
  // A run's returns added up, which is a log return over the length of it.
  run_magnitude_up: "log_return",
  run_magnitude_down: "log_return",
  return_accel: "log_return_change",
  time_since_local_high: "days",
  time_since_local_low: "days",

  day_range: "percent",
  change_30: "percent",
  change_200: "percent",
  // Never above zero: the day itself is one of the days compared.
  from_high_365: "percent",
  vol_21: "volatility",
  falls_share_21: "share",
  ER_21: "share",
  switch_rate_49: "share",
  // Below zero while the price is falling.
  run_length: "days",
  relative_volume_21: "ratio",
  wild_falls_21: "share",
};

const LN2 = Math.log(2);

const divide = (numerator, denominator) => map2(numerator, denominator, (a, b) => a / b);
const subtract = (left, right) => map2(left, right, (a, b) => a - b);
const square = (values) => map1(values, (value) => value * value);
const sqrtClipped = (values) => map1(values, (value) => Math.sqrt(Math.max(value, 0)));

/** The mean return over a window divided by its own standard deviation. */
function trendStrength(returns, window) {
  return divide(
    rollingMean(returns, window),
    clipLower(rollingStd(returns, window), EPS),
  );
}

/** The regression slope of the log price, scaled by the volatility of returns. */
function slopeOverVolatility(logClose, returns, window) {
  return divide(
    rollingSlope(logClose, window),
    clipLower(rollingStd(returns, window), EPS),
  );
}

/**
 * How much of the distance travelled ended up as progress.
 *
 * One means every step went the same way; near zero means the price returned to
 * where it started having moved a great deal on the way.
 */
function efficiencyRatio(logClose, window) {
  const net = map1(diff(logClose, window), Math.abs);
  const gross = clipLower(rollingSum(map1(diff(logClose), Math.abs), window), EPS);
  return divide(net, gross);
}

/** The move over a window in units of what its volatility would predict. */
function returnVolRatio(logClose, returns, window) {
  const scaled = map1(rollingStd(returns, window), (value) => value * Math.sqrt(window));
  return divide(diff(logClose, window), clipLower(scaled, EPS));
}

/** Volatility from the day's range alone, which ignores overnight gaps. */
function parkinson(high, low, window) {
  const logRange = square(map2(high, low, (h, l) => Math.log(h / l)));
  return sqrtClipped(map1(rollingMean(logRange, window), (value) => value / (4 * LN2)));
}

/** Volatility using the range and the open-to-close move together. */
function garmanKlass(open, high, low, close, window) {
  const term = open.map((_, index) => {
    if ([open[index], high[index], low[index], close[index]].some((value) => value === null)) {
      return null;
    }
    const logRange = Math.log(high[index] / low[index]);
    const logMove = Math.log(close[index] / open[index]);
    return 0.5 * logRange ** 2 - (2 * LN2 - 1) * logMove ** 2;
  });
  return sqrtClipped(rollingMean(term, window));
}

/** Volatility of the moves in one direction only. */
function semiVolatility(returns, window, upside) {
  const component = map1(returns, (value) =>
    upside ? Math.max(value, 0) : -Math.min(value, 0),
  );
  return map1(rollingMean(square(component), window), Math.sqrt);
}

function trueRange(high, low, close) {
  const previous = shift(close, 1);
  return high.map((_, index) => {
    if (high[index] === null || low[index] === null) return null;
    const range = high[index] - low[index];
    if (previous[index] === null) return range;
    return Math.max(
      range,
      Math.abs(high[index] - previous[index]),
      Math.abs(low[index] - previous[index]),
    );
  });
}

/**
 * How long the current unbroken run of same-signed returns is, and how far it
 * has carried, counted separately for up and for down.
 *
 * A day of exactly no change ends both runs rather than extending either.
 */
function runs(returns) {
  const filled = fillGaps(returns, 0);
  const lengthUp = [];
  const lengthDown = [];
  const magnitudeUp = [];
  const magnitudeDown = [];
  let up = 0;
  let down = 0;
  let upSize = 0;
  let downSize = 0;

  for (const value of filled) {
    if (value > 0) {
      up += 1;
      upSize += value;
      down = 0;
      downSize = 0;
    } else if (value < 0) {
      down += 1;
      downSize += -value;
      up = 0;
      upSize = 0;
    } else {
      up = 0;
      down = 0;
      upSize = 0;
      downSize = 0;
    }
    lengthUp.push(up);
    lengthDown.push(down);
    magnitudeUp.push(upSize);
    magnitudeDown.push(downSize);
  }
  return { lengthUp, lengthDown, magnitudeUp, magnitudeDown };
}

/**
 * How often direction reverses.
 *
 * A flat day does not count as a reversal and does not interrupt one either:
 * the last non-flat direction is carried across it, so a reversal is counted
 * when the direction before and after differ.
 */
function switchRate(returns, window) {
  const persistent = fillGaps(
    forwardFill(map1(sign(returns), (value) => (value === 0 ? null : value))),
    0,
  );
  const previous = shift(persistent, 1);
  const switched = persistent.map((value, index) => {
    const before = previous[index];
    if (before === null) return 0;
    return value !== 0 && before !== 0 && value !== before ? 1 : 0;
  });
  return rollingMean(switched, window);
}

/**
 * On what share of the last days the direction was not the one of the day
 * before. A flat day keeps the direction before it, and a day with no
 * direction before it is a gap and not a day that kept going.
 */
function shareTurned(returns, window) {
  const direction = forwardFill(map1(sign(returns), (value) => (value === 0 ? null : value)));
  const turned = map2(direction, shift(direction), (now, before) => (now === before ? 0 : 1));
  return rollingMean(turned, window);
}

/**
 * The falls' part in how much the price moved: squared falls over all squared
 * changes. At a half the falls are as wild as the rises. A share and not falls
 * over rises, which three weeks without a rise would divide by zero.
 */
function fallsShare(returns, window) {
  const falls = map1(returns, (value) => Math.min(value, 0));
  return divide(rollingSum(square(falls), window), rollingSum(square(returns), window));
}

/**
 * How much of the spread around the average day lies below it: a half when the
 * wild days fall as far below the average as they rise above it.
 *
 * Counted from the average day and not from zero. From zero, days that fall a
 * little and often count as wild falls, and the share says which way the price
 * went instead of how it moved.
 */
function wildFalls(returns, window) {
  return rolling(returns, window, (values, start, end) => {
    let mean = 0;
    for (let index = start; index <= end; index += 1) mean += values[index] / window;
    let below = 0;
    let all = 0;
    for (let index = start; index <= end; index += 1) {
      const square = (values[index] - mean) ** 2;
      all += square;
      if (values[index] < mean) below += square;
    }
    // Days that are all alike have no spread, only what rounding leaves.
    return all > EPS ** 2 ? below / all : null;
  });
}

/** How far one price is above another, in percent, and below it under zero. */
const percentFrom = (values, others) =>
  map2(values, others, (value, other) => 100 * (value / other - 1));

/**
 * Compute every feature from OHLCV rows.
 *
 * @param {Array<{date: string, open: number, high: number, low: number, close: number, volume: number}>} rows
 *   in date order, as the price reader returns them.
 * @returns {{dates: string[], series: Record<string, (number|null)[]>}}
 */
export function computeFeatures(rows, config = CONFIG) {
  if (!Array.isArray(rows) || rows.length === 0) {
    throw new Error("computeFeatures needs at least one price row.");
  }

  const dates = rows.map((row) => row.date);
  const open = rows.map((row) => row.open);
  const high = rows.map((row) => row.high);
  const low = rows.map((row) => row.low);
  const close = rows.map((row) => row.close);
  const volume = rows.map((row) => row.volume);

  const logClose = map1(close, Math.log);
  const r1 = diff(logClose);

  const range = clipLower(subtract(high, low), EPS);
  const body = subtract(close, open);
  const bandHigh = rollingMax(high, config.band);
  const bandLow = rollingMin(low, config.band);
  const bandSpan = clipLower(subtract(bandHigh, bandLow), EPS);

  const equilibriumVol = clipLower(
    map1(rollingStd(r1, config.equilibrium), (value) => value * Math.sqrt(config.equilibrium)),
    EPS,
  );

  const volumeLog = map1(volume, Math.log1p);
  const volumeMean = clipLower(rollingMean(volume, config.volume), EPS);
  const volumeZ = divide(
    subtract(volumeLog, rollingMean(volumeLog, config.adapt)),
    clipLower(rollingStd(volumeLog, config.adapt), EPS),
  );

  const tr = trueRange(high, low, close);
  const atr = rollingMean(tr, config.atr);
  const runDescriptors = runs(r1);

  const series = {
    open,
    high,
    low,
    close,
    volume,

    r1,
    R_3: diff(logClose, config.returnFast),
    R_7: diff(logClose, config.returnMid),
    R_14: diff(logClose, config.returnSlow),

    TS_20: trendStrength(r1, config.trendShort),
    TS_50: trendStrength(r1, config.trendMid),
    TS_200: trendStrength(r1, config.trendLong),
    LR_20: slopeOverVolatility(logClose, r1, config.trendShort),
    LR_50: slopeOverVolatility(logClose, r1, config.trendMid),
    LR_200: slopeOverVolatility(logClose, r1, config.trendLong),
    ER_20: efficiencyRatio(logClose, config.trendShort),
    ER_50: efficiencyRatio(logClose, config.trendMid),
    ER_200: efficiencyRatio(logClose, config.trendLong),
    RVR_20: returnVolRatio(logClose, r1, config.trendShort),
    RVR_50: returnVolRatio(logClose, r1, config.trendMid),
    RVR_200: returnVolRatio(logClose, r1, config.trendLong),

    vol_20: rollingStd(r1, config.volatility),
    true_range: tr,
    atr,
    atr_pct: divide(atr, clipLower(close, EPS)),
    parkinson_vol: parkinson(high, low, config.volatility),
    garman_klass_vol: garmanKlass(open, high, low, close, config.volatility),
    ewma_vol: map1(ewmMean(square(r1), config.ewmaSpan), Math.sqrt),
    upside_semi_vol: semiVolatility(r1, config.volatility, true),
    downside_semi_vol: semiVolatility(r1, config.volatility, false),

    band_hi: bandHigh,
    band_lo: bandLow,
    band_w: divide(bandSpan, clipLower(close, EPS)),
    band_pos: clip01(divide(subtract(close, bandLow), bandSpan)),
    dist_from_mean_vol_units: divide(
      subtract(logClose, rollingMean(logClose, config.equilibrium)),
      equilibriumVol,
    ),

    candle_body: body,
    candle_range: range,
    body_to_range_ratio: divide(body, range),
    upper_wick_ratio: divide(
      high.map((value, index) => value - Math.max(open[index], close[index])),
      range,
    ),
    lower_wick_ratio: divide(
      low.map((value, index) => Math.min(open[index], close[index]) - value),
      range,
    ),
    close_in_range: clip01(divide(subtract(close, low), range)),

    volume_log1p: volumeLog,
    relative_volume_20: divide(volume, volumeMean),
    volume_z: volumeZ,

    switch_rate_50: switchRate(r1, config.switching),
    run_length_up: runDescriptors.lengthUp,
    run_length_down: runDescriptors.lengthDown,
    run_magnitude_up: runDescriptors.magnitudeUp,
    run_magnitude_down: runDescriptors.magnitudeDown,
    return_accel: diff(r1),
    time_since_local_high: rollingAgeOfExtreme(high, config.localExtrema, "max"),
    time_since_local_low: rollingAgeOfExtreme(low, config.localExtrema, "min"),

    day_range: percentFrom(high, low),
    change_30: percentFrom(close, shift(close, config.month)),
    change_200: percentFrom(close, shift(close, config.longRun)),
    from_high_365: percentFrom(close, rollingMax(high, config.year)),
    vol_21: rollingStd(r1, config.weeks),
    falls_share_21: fallsShare(r1, config.weeks),
    wild_falls_21: wildFalls(r1, config.weeks),
    ER_21: efficiencyRatio(logClose, config.weeks),
    switch_rate_49: shareTurned(r1, config.weeksSwitching),
    // Counted from the first change: the first day has none.
    run_length: r1.map((change, index) => (change === null
      ? null : runDescriptors.lengthUp[index] - runDescriptors.lengthDown[index])),
    relative_volume_21: divide(volume, clipLower(rollingMean(volume, config.weeks), EPS)),
  };

  for (const window of config.smaWindows) {
    series[`sma_${window}`] = rollingMean(close, window);
  }

  // A division whose denominator vanished leaves an infinity, which is not a
  // measurement: treat it as missing like any other gap.
  const ordered = {};
  for (const name of FEATURES) ordered[name] = finiteOnly(series[name]);
  return { dates, series: ordered };
}
