// The view state lives in the URL and nowhere else: what a reader sees is what
// a link reproduces. Everything here is pure, so the round trip can be tested
// without a browser; the page owns history.replaceState.
//
// Two pages hold state, and they hold different things. The dashboard shows
// some of six named charts over a period, on a scale, with a window the similarity
// search asks about; the explorer shows any of about a hundred series over a
// period, overlaid or stacked. So a parameter is described once -- how it
// reads and whether it is a list -- and a page names the parameters it has,
// in the order its links spell them. One reader per parameter, shared: a
// second implementation of "is this a day" would be a second answer.
//
// `from` and `to` are UTC days or null, meaning "the default period" -- which
// the page resolves, because what it comes to depends on where the data ends.
// A link to the whole history spells its days out rather than leaving them
// off. `charts` is an ordered list of chart ids, and the order is the order
// they are drawn in. `series` is what the explorer is drawing. `layout` is
// whether those share one pair of axes or get one chart each. `scale` is how
// the value axes are drawn, and applies only to the charts that have one.
// `data` is a git commit the datasets are read from, or null for whatever is
// published now.
//
// `addresses` is which of its two measures the addresses chart draws: how many
// there are, or how much bitcoin they hold.
//
// `q` and `qlen` are the window the similarity search asks about: the last day
// of it, or null for the most recent one the data can answer, and how many days
// long it is. They are not `from` and `to`. The period is what the charts show,
// months or years of it, and the query is a handful of days inside that -- so a
// reader comparing one week against the history is not also forced to look at
// one week.

/** Every chart there is, in the order the page draws them. */
export const CHARTS = ["price", "amounts", "bands", "addresses", "fees", "coins"];

/** The ones a link that names none shows. The others are a button away. */
export const DEFAULT_CHARTS = ["price", "amounts", "bands", "addresses"];

export const SCALES = ["log", "linear"];

export const ADDRESS_MEASURES = ["number", "bitcoin"];

// Overlaid, everything on one pair of axes, or stacked, one chart each on a
// shared and linked date axis. Not a third thing: a grid of small multiples
// was considered and is the same question asked of the browser's window width.
export const LAYOUTS = ["overlay", "stacked"];

// A choice rather than any number. A one-day "window" is a single candle and
// not a stretch, and a long one leaves so few earlier windows to rank that the
// median distance they set the scale by stops meaning anything.
export const QUERY_LENGTHS = [3, 5, 10, 20];

// Short or full, lower case. Git abbreviates to seven and a full sha is forty;
// anything else is not a commit, and pinning to it would quietly fall back to
// today's data under a link that promises otherwise.
const COMMIT = /^[0-9a-f]{7,40}$/;

export const DEFAULTS = Object.freeze({
  from: null,
  to: null,
  charts: DEFAULT_CHARTS,
  data: null,
  // Log by default: bitcoin's price and its daily amounts both span several
  // orders of magnitude, and a linear axis of them is a flat line with a spike.
  scale: "log",
  // Null, not the latest day: which day that is depends on the data, so a link
  // that named it would answer a different question once a day. Null asks for
  // the most recent window there is, whenever it is opened.
  q: null,
  qlen: 5,
  addresses: "number",
});

export const EXPLORER_DEFAULTS = Object.freeze({
  from: null,
  to: null,
  // Null, not the empty list, and the two are different states. Null is "the
  // page chooses", the way a null period is, and the explorer chooses the
  // first selection. The empty list is a reader's own answer -- they cleared
  // the picker -- and a link has to be able to say that, or pressing None and
  // copying the link would hand somebody back the price.
  series: null,
  layout: "overlay",
  // The overlays are in the link because turning them off is visibly a
  // different page, and a link that gave them back would be a link to
  // something the reader was not looking at.
  swings: true,
  pivots: false,
  // Whether each series is drawn as it is, or as the share of the year before
  // it that was lower.
  past: false,
  data: null,
  // Log, as everywhere else on this site, and for the same reason: a price and
  // a daily amount both span orders of magnitude. Unlike everywhere else it is
  // only what the reader would like. A series that touches zero cannot be
  // drawn on a log axis, and most of this table touches zero.
  scale: "log",
});

const DAY = /^\d{4}-\d{2}-\d{2}$/;

/** The parameters each page has, in the order its links spell them. */
export const DASHBOARD = Object.freeze({
  // Appended rather than slotted in, so every link written before the search
  // or the addresses existed still serialises to exactly the string it did then.
  keys: Object.freeze(["from", "to", "charts", "scale", "data", "q", "qlen", "addresses"]),
  defaults: DEFAULTS,
});

export const EXPLORER = Object.freeze({
  // Appended rather than slotted in, the same as the dashboard's search
  // parameters were: a link written before the scale existed still serialises
  // to exactly the string it did then.
  keys: Object.freeze(["from", "to", "series", "layout", "swings", "pivots", "data", "scale",
    "past"]),
  defaults: EXPLORER_DEFAULTS,
});

// Written as a comma list and compared element by element, not as one string:
// an order is part of the state.
const LISTS = new Set(["charts", "series"]);

// Written as on or off rather than true or false. Only one of the two ever
// appears in a link -- a parameter at its default is left out -- so this is
// the word a reader meets, and "swings=off" says what it does.
const FLAGS = new Set(["swings", "pivots", "past"]);

function isDay(value) {
  if (!DAY.test(value)) return false;
  // The pattern admits 2026-02-30. Date parses it and rolls over into March, so
  // round-tripping the parsed date is what actually rejects it.
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function asParams(search) {
  if (search instanceof URLSearchParams) return search;
  const text = String(search ?? "");
  // Accepts "?a=1", "a=1" and a whole URL, so a caller can hand over
  // location.search or a pasted link without unwrapping it first.
  const query = text.includes("?") ? text.slice(text.indexOf("?") + 1) : text;
  return new URLSearchParams(query);
}

/** The comma list a names parameter is written as, trimmed and deduplicated. */
function names(raw) {
  const wanted = [];
  for (const name of raw.split(",").map((one) => one.trim()).filter(Boolean)) {
    // A repeated name would draw the same thing twice and make what is drawn
    // disagree with the URL that produced it.
    if (!wanted.includes(name)) wanted.push(name);
  }
  return wanted;
}

// A reader returns the value, or undefined to keep the default -- and says
// into `issues` why, because a hand-edited link should show the page and
// report what it ignored, not a blank screen.

function readDay(key, raw, issues) {
  const value = raw.trim();
  if (isDay(value)) return value;
  issues.push(`${key}: "${value}" is not a day (YYYY-MM-DD)`);
  return undefined;
}

function readCharts(key, raw, issues, { known }) {
  const wanted = names(raw);
  if (!wanted.length) {
    issues.push("charts is empty");
    return undefined;
  }
  const charts = wanted.filter((name) => {
    if (known.includes(name)) return true;
    issues.push(`charts: "${name}" is not a chart`);
    return false;
  });
  return charts.length ? charts : undefined;
}

/**
 * The explorer's series, accepted as written.
 *
 * Nothing here knows what a series is called: the names are worked out in the
 * browser from files this module never sees, and the table they come from is
 * not loaded when the link is read. So the page checks them against the table
 * it gets and says which it could not find. An empty list is a state and not a
 * mistake -- "nothing picked" is something the explorer draws -- where an
 * empty chart list would mean a dashboard with no charts at all.
 */
function readSeries(key, raw) {
  return names(raw);
}

function oneOf(allowed) {
  return (key, raw, issues) => {
    const value = raw.trim();
    if (allowed.includes(value)) return value;
    issues.push(`${key}: "${value}" is not ${allowed.join(" or ")}`);
    return undefined;
  };
}

function readFlag(key, raw, issues) {
  const value = raw.trim().toLowerCase();
  if (value === "on") return true;
  if (value === "off") return false;
  issues.push(`${key}: "${value}" is not on or off`);
  return undefined;
}

function readCommit(key, raw, issues) {
  const value = raw.trim().toLowerCase();
  if (COMMIT.test(value)) return value;
  issues.push(`${key}: "${value}" is not a commit`);
  return undefined;
}

function readLength(key, raw, issues) {
  const value = raw.trim();
  // Compared as a number so "05" is five, but only after the text is known to
  // be digits: Number(" ") is nought and Number("5x") is NaN.
  const length = /^\d+$/.test(value) ? Number(value) : null;
  if (length !== null && QUERY_LENGTHS.includes(length)) return length;
  issues.push(`${key}: "${value}" is not ${QUERY_LENGTHS.join(", ")}`);
  return undefined;
}

const READERS = {
  from: readDay,
  to: readDay,
  q: readDay,
  charts: readCharts,
  series: readSeries,
  layout: oneOf(LAYOUTS),
  swings: readFlag,
  pivots: readFlag,
  past: readFlag,
  scale: oneOf(SCALES),
  data: readCommit,
  qlen: readLength,
  addresses: oneOf(ADDRESS_MEASURES),
};

/**
 * Read the state out of a query string. Never throws: anything unreadable
 * falls back to the default and is reported, because a hand-edited link
 * should show the page and say what it ignored, not a blank screen.
 */
export function readState(search, options = {}) {
  const shape = options.shape ?? DASHBOARD;
  const known = options.known ?? CHARTS;
  const defaults = options.defaults ?? shape.defaults;
  const params = asParams(search);
  const issues = [];
  const state = {};
  for (const key of shape.keys) {
    state[key] = Array.isArray(defaults[key]) ? [...defaults[key]] : defaults[key];
  }

  for (const key of params.keys()) {
    if (!shape.keys.includes(key)) issues.push(`unknown parameter "${key}"`);
  }

  for (const key of shape.keys) {
    if (!params.has(key)) continue;
    const got = READERS[key](key, params.get(key), issues, { known });
    if (got !== undefined) state[key] = got;
  }

  if (state.from && state.to && state.from > state.to) {
    // Both are dropped rather than swapped: a reversed range is as likely to be
    // a typo in one of them as an inversion, and guessing hides the mistake.
    issues.push(`from ${state.from} is after to ${state.to}`);
    state.from = defaults.from;
    state.to = defaults.to;
  }

  return { state, issues };
}

function sameList(left, right) {
  if (left === right) return true;
  if (!Array.isArray(left) || !Array.isArray(right)) return false;
  return left.length === right.length && left.every((name, index) => name === right[index]);
}

/**
 * Write the state back as a query string, beginning with "?" or empty when the
 * state is the default. Anything at its default is left out, so the common
 * link stays short and a long one means something was actually chosen.
 */
export function writeSearch(state, options = {}) {
  const shape = options.shape ?? DASHBOARD;
  const defaults = options.defaults ?? shape.defaults;
  const params = new URLSearchParams();
  for (const key of shape.keys) {
    if (LISTS.has(key)) {
      const list = state[key] === undefined ? defaults[key] : state[key];
      // An empty list is written as `series=`, which is how a reader who
      // picked nothing says so; only a list equal to the default drops out.
      if (!sameList(list, defaults[key])) params.set(key, (list ?? []).join(","));
      continue;
    }
    const value = state[key] ?? null;
    if (value === null || value === defaults[key]) continue;
    params.set(key, FLAGS.has(key) ? (value ? "on" : "off") : value);
  }
  // The comma is given back its own shape. URLSearchParams escapes it, and a
  // list of thirteen names spelled with thirteen %2C in it is a link nobody
  // can read, which is half of what a link is for. It is a sub-delimiter and
  // legal unescaped in a query, and a link written either way still parses,
  // so this changes how a link reads and not what it means.
  const query = params.toString().replace(/%2C/g, ",");
  return query ? `?${query}` : "";
}

/** Two states are the same when the same link would produce both. */
export function sameState(left, right, options = {}) {
  return writeSearch(left, options) === writeSearch(right, options);
}
