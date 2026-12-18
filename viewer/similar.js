// Which earlier stretches of days looked like this one.
//
// Each day is described by the shape of its candle rather than by its price --
// range, net move, the two shadows, the body as a fraction of the range, the
// direction -- so a stretch of five days is a point in forty dimensions and
// every earlier stretch can be ranked by its distance from it.
//
// The dashboard asks a narrower question than the tool this is copied from,
// and the narrowing is what makes it safe to put in front of a reader:
//
//   - **Only earlier windows.** A candidate must end before the query begins,
//     and the scale the distance is measured in is fitted on those candidates
//     alone. The tool makes this a flag that is off by default, so its
//     research mode will offer a week from 2025 as a precedent for a week in
//     2019. A reader choosing a window on a chart is asking "has this happened
//     before?", and an answer from afterwards is not an answer to it.
//   - **No outcomes.** What the matched weeks did next is not shown here, and
//     is not computed here. "The median return after these weeks was x" is a
//     claim about the future, and a claim is measured offline, in an article,
//     against a baseline that says what all weeks did. Ranking three thousand
//     candidates is exactly the situation that makes a baseline necessary.
//
// What is left is a search: these are the windows, this is how far away each
// one is, here is each on the chart. That much the browser can honestly do.
//
// Similarity is relative to the question asked. `tau` is the median distance
// among this query's own candidates, so 0.58 means something different for a
// different week -- which is why tau and the candidate count are returned
// beside the matches rather than folded into them, and why a reader who can
// drag the window has to be shown them.
//
// The rules are copied from `candlestick_research_tool_v4.py`, the tool the
// article `which-weeks-looked-like-this-one` is about, so that the two can be
// compared on the same window. They are not improvements on it.

const F = 8;
const EXCLUDE = 10;
const MIN_HISTORY = 300;

/** The eight numbers that describe one candle, for every day. */
export function candleFeatures(rows) {
  const n = rows.length;
  const out = new Float64Array(n * F);
  for (let i = 0; i < n; i += 1) {
    const { open, high, low, close } = rows[i];
    // The first day has no previous close, so it stands in with its own open.
    const prev = i === 0 ? rows[0].open : rows[i - 1].close;
    const range = high - low;
    const net = close - open;
    const upper = high - Math.max(open, close);
    const lower = Math.min(open, close) - low;
    const frac = (v) => (range > 0 ? v / range : 0);
    out[i * F + 0] = range / prev;
    out[i * F + 1] = net / prev;
    out[i * F + 2] = upper / prev;
    out[i * F + 3] = lower / prev;
    out[i * F + 4] = frac(upper);
    out[i * F + 5] = frac(lower);
    out[i * F + 6] = frac(Math.abs(net));
    out[i * F + 7] = Math.sign(net);
  }
  return out;
}

/**
 * The starts of every window that may stand as a precedent for the query.
 *
 * Three rules, all of them the tool's: the window ends before the query
 * begins, it does not start within `exclude` days of the query's own start,
 * and it does not overlap the query. The last two are redundant once the
 * first holds for short windows, and are kept because dropping a rule that
 * looks redundant is how the two implementations stop agreeing.
 */
export function candidateStarts(n, start, end, length, exclude = EXCLUDE) {
  const out = [];
  const near = Math.max(0, start - exclude);
  for (let at = 0; at + length <= n && at + length - 1 < start; at += 1) {
    if (at >= near && at <= start + exclude) continue;
    if (!(at + length - 1 < start || at > end)) continue;
    out.push(at);
  }
  return out;
}

/**
 * The spread of each of the window's positions, over the candidates alone.
 *
 * Fitted on the candidates and not on the whole history, because a scale
 * fitted on the whole history is fitted partly on days after the query, and
 * then "only earlier windows" is true of the search but not of the ruler it
 * measures with. The means cancel in a difference of two standardised
 * vectors, so only the spread is returned.
 */
export function windowScale(features, starts, dim) {
  const mean = new Float64Array(dim);
  const spread = new Float64Array(dim);
  for (const at of starts) {
    for (let k = 0; k < dim; k += 1) mean[k] += features[at * F + k];
  }
  for (let k = 0; k < dim; k += 1) mean[k] /= starts.length;
  for (const at of starts) {
    for (let k = 0; k < dim; k += 1) {
      const d = features[at * F + k] - mean[k];
      spread[k] += d * d;
    }
  }
  for (let k = 0; k < dim; k += 1) {
    spread[k] = Math.sqrt(spread[k] / starts.length) || 1;
  }
  return spread;
}

/** The median of an array of numbers, which is not sorted in place. */
export function median(values) {
  const ordered = [...values].sort((a, b) => a - b);
  if (!ordered.length) return null;
  const middle = ordered.length / 2;
  return ordered.length % 2
    ? ordered[Math.floor(middle)]
    : (ordered[middle - 1] + ordered[middle]) / 2;
}

const NOTHING = { tau: null, matches: [], candidates: 0, history: 0 };

/**
 * The earlier windows most like the one asked about, nearest first.
 *
 * Similarity is `exp(-distance / tau)` with tau the median distance among the
 * candidates, which is why it is returned beside the matches rather than left
 * implicit: without it a similarity does not say what it is a similarity to.
 *
 * `history` is how many days sit before the query, so that a query with no
 * matches can be told apart from one the history is too short to answer.
 */
export function mostSimilar(rows, from, to, options = {}) {
  const {
    minSimilarity = 0.5,
    exclude = EXCLUDE,
    minHistory = MIN_HISTORY,
  } = options;
  const n = rows.length;
  const start = rows.findIndex((row) => row.date === from);
  const end = rows.findIndex((row) => row.date === to);
  if (start < 0 || end < start) return NOTHING;

  // The tool's floor, and worth keeping: tau is a median over the candidates,
  // and a median of a handful of windows is a number without a meaning. A
  // query this early in the history gets no answer rather than a thin one.
  if (start < minHistory) return { ...NOTHING, history: start };

  const length = end - start + 1;
  const dim = length * F;
  const starts = candidateStarts(n, start, end, length, exclude);
  if (!starts.length) return { ...NOTHING, history: start };

  const features = candleFeatures(rows);
  const spread = windowScale(features, starts, dim);

  const distance = (at) => {
    let sum = 0;
    for (let k = 0; k < dim; k += 1) {
      const d = (features[at * F + k] - features[start * F + k]) / spread[k];
      sum += d * d;
    }
    return Math.sqrt(sum);
  };

  const found = starts.map((at) => ({ at, distance: distance(at) }));
  const tau = median(found.map((one) => one.distance));

  const matches = found
    .map(({ at, distance: d }) => ({
      from: rows[at].date,
      to: rows[at + length - 1].date,
      distance: d,
      similarity: Math.exp(-d / tau),
    }))
    .filter((one) => one.similarity >= minSimilarity)
    .sort((a, b) => a.distance - b.distance);

  return { tau, matches, candidates: starts.length, history: start };
}

// ---- what the page asks, and what it says back ------------------------------

const counted = new Intl.NumberFormat("en-GB");

/**
 * The window a query day and a length name, or null when the data has none.
 *
 * The day given is the window's last, because a reader asking "has this
 * happened before?" means the stretch that just ended, not one that is about
 * to start. A null day means the most recent window the data can offer.
 */
export function queryWindow(rows, day, length) {
  if (!Number.isInteger(length) || length < 1 || rows.length < length) return null;
  const end = day === null || day === undefined
    ? rows.length - 1
    : rows.findIndex((row) => row.date === day);
  if (end < 0 || end - length + 1 < 0) return null;
  return { from: rows[end - length + 1].date, to: rows[end].date };
}

/**
 * One sentence about a result, carrying the three things a reader cannot read
 * the matches without: how many earlier windows were ranked, that they are all
 * earlier, and the median distance the similarities are scaled by. Without the
 * last of those a similarity of 0.58 looks like a property of the week, when it
 * is a property of the week and its own candidates together.
 */
export function describeSearch(result, options = {}) {
  const { from = "", length = 0, minSimilarity = 0.5, minHistory = MIN_HISTORY } = options;
  const { tau, matches, candidates, history } = result;
  const span = `${length}-day`;
  // Two decimals, as the threshold is written everywhere else, so a reader
  // comparing the page against the article is comparing the same string.
  const bar = minSimilarity.toFixed(2);

  if (tau === null) {
    return candidates === 0 && history < minHistory
      ? `Only ${counted.format(history)} days come before ${from}, and ranking `
        + `earlier windows against it needs at least ${counted.format(minHistory)}.`
      : `There is no earlier ${span} window to compare ${from} against.`;
  }

  const scale = `a scale set by their own median distance of ${tau.toFixed(2)}`;
  if (!matches.length) {
    return `None of the ${counted.format(candidates)} ${span} windows ending before `
      + `${from} reach ${bar} similarity to it on ${scale}. `
      + `That makes it unusual, rather than the threshold wrong.`;
  }
  const n = matches.length;
  return `${counted.format(n)} of the ${counted.format(candidates)} ${span} windows `
    + `ending before ${from} ${n === 1 ? "reaches" : "reach"} ${bar} similarity `
    + `to it, on ${scale}.`;
}
