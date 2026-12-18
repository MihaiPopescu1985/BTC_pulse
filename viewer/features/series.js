// Rolling primitives over an array of numbers and gaps.
//
// A gap is null. Every window here needs its whole width present: a window
// holding a gap yields a gap, rather than an average of whatever happened to be
// there. That is what keeps a feature from appearing to exist before enough
// history has accumulated for it to mean anything.
//
// The windowed functions add each window up from scratch rather than carrying
// a running sum: over log prices a running sum loses low-order digits to
// cancellation, which would turn an exact agreement into an approximate one
// for no gain.
//
// What they do not do is copy each window out in order to read it. The windows
// overlap, so the copy costs more than the arithmetic it feeds: a 730-day
// window over nine years copies two and a half million numbers to add up three
// thousand. A reducer is handed the bounds of its window and reads the series
// in place.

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

/**
 * How many gaps lie before each position, so that a window's bounds say
 * whether it is whole.
 *
 * The windows overlap, so asking each one separately reads most values as many
 * times as the window is wide. Counting the gaps once makes the question a
 * subtraction.
 */
function gapsBefore(values) {
  const counts = new Int32Array(values.length + 1);
  for (let index = 0; index < values.length; index += 1) {
    counts[index + 1] = counts[index] + (values[index] === null ? 1 : 0);
  }
  return counts;
}

/**
 * Reduce every whole window of this width, and leave the rest as gaps.
 *
 * `reduce(values, start, end)` is given the series and the bounds of one
 * window, `end` included, and reads it where it lies.
 */
export function rolling(values, window, reduce) {
  const out = new Array(values.length).fill(null);
  if (window < 1) return out;
  const gaps = gapsBefore(values);
  for (let end = window - 1; end < values.length; end += 1) {
    const start = end - window + 1;
    if (gaps[end + 1] === gaps[start]) out[end] = reduce(values, start, end);
  }
  return out;
}

function sum(values, start, end) {
  let total = 0;
  for (let index = start; index <= end; index += 1) total += values[index];
  return total;
}

export function rollingSum(values, window) {
  return rolling(values, window, sum);
}

export function rollingMean(values, window) {
  return rolling(values, window, (series, start, end) => sum(series, start, end) / window);
}

/** Population standard deviation, matching ddof=0. */
export function rollingStd(values, window) {
  return rolling(values, window, (series, start, end) => {
    const mean = sum(series, start, end) / window;
    let variance = 0;
    for (let index = start; index <= end; index += 1) {
      variance += (series[index] - mean) ** 2;
    }
    return Math.sqrt(variance / window);
  });
}

export function rollingMax(values, window) {
  return rolling(values, window, (series, start, end) => {
    let best = series[start];
    for (let index = start + 1; index <= end; index += 1) best = Math.max(best, series[index]);
    return best;
  });
}

export function rollingMin(values, window) {
  return rolling(values, window, (series, start, end) => {
    let best = series[start];
    for (let index = start + 1; index <= end; index += 1) best = Math.min(best, series[index]);
    return best;
  });
}

/**
 * How many steps back the window's extreme sits, 0 meaning the latest value.
 *
 * Ties go to the earliest occurrence, so a flat stretch at the extreme reports
 * the age of the first day that reached it rather than the most recent.
 */
export function rollingAgeOfExtreme(values, window, mode) {
  const better = mode === "max" ? (a, b) => a > b : (a, b) => a < b;
  return rolling(values, window, (series, start, end) => {
    let at = start;
    for (let index = start + 1; index <= end; index += 1) {
      if (better(series[index], series[at])) at = index;
    }
    return end - at;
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
  return rolling(values, window, (series, start, end) => {
    const mean = sum(series, start, end) / window;
    let covariance = 0;
    for (let position = 0; position < window; position += 1) {
      covariance += (series[start + position] - mean) * x[position];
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
