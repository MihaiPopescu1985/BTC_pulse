// Rolling primitives over an array of numbers and gaps.
//
// A gap is null. Every window here needs its whole width present: a window
// holding a gap yields a gap, rather than an average of whatever happened to be
// there. That is what keeps a feature from appearing to exist before enough
// history has accumulated for it to mean anything.
//
// The windowed functions walk each window directly instead of carrying a
// running sum. Over a few thousand days that costs nothing measurable, and a
// running sum over log prices loses low-order digits to cancellation, which
// would turn an exact agreement into an approximate one for no gain.

const EPS = 1e-8;

export { EPS };

export function clipLower(values, lower) {
  return values.map((value) => (value === null ? null : Math.max(value, lower)));
}

export function clip01(values) {
  return values.map((value) => (value === null ? null : Math.min(1, Math.max(0, value))));
}

/** x[i] - x[i - periods]. */
export function diff(values, periods = 1) {
  return values.map((value, index) => {
    if (index < periods) return null;
    const earlier = values[index - periods];
    if (value === null || earlier === null) return null;
    return value - earlier;
  });
}

export function shift(values, periods = 1) {
  return values.map((_, index) => {
    const source = index - periods;
    return source < 0 || source >= values.length ? null : values[source];
  });
}

export function map1(values, fn) {
  return values.map((value) => (value === null ? null : fn(value)));
}

export function map2(left, right, fn) {
  return left.map((value, index) => {
    const other = right[index];
    return value === null || other === null ? null : fn(value, other);
  });
}

function fullWindow(values, index, window) {
  if (index < window - 1) return null;
  const slice = values.slice(index - window + 1, index + 1);
  return slice.some((value) => value === null) ? null : slice;
}

export function rolling(values, window, reduce) {
  return values.map((_, index) => {
    const slice = fullWindow(values, index, window);
    return slice === null ? null : reduce(slice);
  });
}

const sum = (slice) => slice.reduce((total, value) => total + value, 0);

export function rollingSum(values, window) {
  return rolling(values, window, sum);
}

export function rollingMean(values, window) {
  return rolling(values, window, (slice) => sum(slice) / slice.length);
}

/** Population standard deviation, matching ddof=0. */
export function rollingStd(values, window) {
  return rolling(values, window, (slice) => {
    const mean = sum(slice) / slice.length;
    const variance = slice.reduce((total, value) => total + (value - mean) ** 2, 0) / slice.length;
    return Math.sqrt(variance);
  });
}

export function rollingMax(values, window) {
  return rolling(values, window, (slice) => Math.max(...slice));
}

export function rollingMin(values, window) {
  return rolling(values, window, (slice) => Math.min(...slice));
}

/**
 * How many steps back the window's extreme sits, 0 meaning the latest value.
 *
 * Ties go to the earliest occurrence, so a flat stretch at the extreme reports
 * the age of the first day that reached it rather than the most recent.
 */
export function rollingAgeOfExtreme(values, window, mode) {
  const better = mode === "max" ? (a, b) => a > b : (a, b) => a < b;
  return values.map((_, index) => {
    const slice = fullWindow(values, index, window);
    if (slice === null) return null;
    let at = 0;
    for (let position = 1; position < slice.length; position += 1) {
      if (better(slice[position], slice[at])) at = position;
    }
    return window - 1 - at;
  });
}

/**
 * Exponentially weighted mean, unadjusted, as a recursion from the first value.
 *
 * A gap carries the previous value forward rather than resetting the average,
 * and only values actually seen count towards the minimum, so a gap early in
 * the series delays the first result by one step.
 */
export function ewmMean(values, span, minPeriods = span) {
  const alpha = 2 / (span + 1);
  const out = new Array(values.length).fill(null);
  let current = null;
  let seen = 0;
  values.forEach((value, index) => {
    if (value !== null) {
      current = current === null ? value : (1 - alpha) * current + alpha * value;
      seen += 1;
    }
    if (seen >= minPeriods) out[index] = current;
  });
  return out;
}

/**
 * The slope of a least-squares line through the window, in units of its own
 * standard deviation.
 *
 * Only the x values are centred up front: they are the same for every window,
 * so the denominator is a constant.
 */
export function rollingSlope(values, window) {
  const centre = (window - 1) / 2;
  const x = Array.from({ length: window }, (_, index) => index - centre);
  const denominator = x.reduce((total, value) => total + value * value, 0);
  return values.map((_, index) => {
    const slice = fullWindow(values, index, window);
    if (slice === null) return null;
    const mean = sum(slice) / slice.length;
    let covariance = 0;
    for (let position = 0; position < window; position += 1) {
      covariance += (slice[position] - mean) * x[position];
    }
    return covariance / denominator;
  });
}

export function sign(values) {
  return map1(values, (value) => Math.sign(value));
}

/** Carry the last value forward across gaps. */
export function forwardFill(values) {
  let last = null;
  return values.map((value) => {
    if (value !== null) last = value;
    return last;
  });
}

export function fillGaps(values, replacement) {
  return values.map((value) => (value === null ? replacement : value));
}

/** An infinity is a gap: it is the result of dividing by something that vanished. */
export function finiteOnly(values) {
  return values.map((value) => (value === null || !Number.isFinite(value) ? null : value));
}
