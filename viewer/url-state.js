// The view state lives in the URL and nowhere else: what a reader sees is what
// a link reproduces. Everything here is pure, so the round trip can be tested
// without a browser; the page owns history.replaceState.
//
// Shape: { from, to, charts, scale, data }. `from` and `to` are UTC days or
// null, meaning "the whole range". `charts` is an ordered list of chart ids,
// and the order is the order they are drawn in. `scale` is how the value axes
// are drawn, and applies only to the charts that have one. `data` is a git
// commit the datasets are read from, or null for whatever is published now.

export const DEFAULT_CHARTS = ["price", "amounts", "bands"];

export const SCALES = ["log", "linear"];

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
});

const DAY = /^\d{4}-\d{2}-\d{2}$/;

// The order parameters are written in. A state always serialises the same way,
// which is what makes two links comparable and "Copy link" idempotent.
const KEYS = ["from", "to", "charts", "scale", "data"];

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

function readCharts(raw, known, issues) {
  const wanted = raw.split(",").map((name) => name.trim()).filter(Boolean);
  if (!wanted.length) {
    issues.push("charts is empty");
    return null;
  }
  const charts = [];
  for (const name of wanted) {
    if (!known.includes(name)) {
      issues.push(`charts: "${name}" is not a chart`);
      continue;
    }
    // A repeated id would draw the same chart twice and make the layout
    // disagree with the URL that produced it.
    if (!charts.includes(name)) charts.push(name);
  }
  return charts.length ? charts : null;
}

/**
 * Read the state out of a query string. Never throws: anything unreadable
 * falls back to the default and is reported, because a hand-edited link
 * should show the dashboard and say what it ignored, not a blank page.
 */
export function readState(search, options = {}) {
  const known = options.known ?? DEFAULT_CHARTS;
  const defaults = options.defaults ?? DEFAULTS;
  const params = asParams(search);
  const issues = [];
  const state = {
    from: defaults.from, to: defaults.to,
    charts: [...defaults.charts], scale: defaults.scale, data: defaults.data,
  };

  for (const key of params.keys()) {
    if (!KEYS.includes(key)) issues.push(`unknown parameter "${key}"`);
  }

  for (const key of ["from", "to"]) {
    if (!params.has(key)) continue;
    const value = params.get(key).trim();
    if (isDay(value)) state[key] = value;
    else issues.push(`${key}: "${value}" is not a day (YYYY-MM-DD)`);
  }

  if (state.from && state.to && state.from > state.to) {
    // Both are dropped rather than swapped: a reversed range is as likely to be
    // a typo in one of them as an inversion, and guessing hides the mistake.
    issues.push(`from ${state.from} is after to ${state.to}`);
    state.from = defaults.from;
    state.to = defaults.to;
  }

  if (params.has("charts")) {
    const charts = readCharts(params.get("charts"), known, issues);
    if (charts) state.charts = charts;
  }

  if (params.has("data")) {
    const value = params.get("data").trim().toLowerCase();
    if (COMMIT.test(value)) state.data = value;
    else issues.push(`data: "${value}" is not a commit`);
  }

  if (params.has("scale")) {
    const value = params.get("scale").trim();
    if (SCALES.includes(value)) state.scale = value;
    else issues.push(`scale: "${value}" is not ${SCALES.join(" or ")}`);
  }

  return { state, issues };
}

function sameCharts(charts, defaults) {
  return charts.length === defaults.length && charts.every((name, index) => name === defaults[index]);
}

/**
 * Write the state back as a query string, beginning with "?" or empty when the
 * state is the default. Anything at its default is left out, so the common
 * link stays short and a long one means something was actually chosen.
 */
export function writeSearch(state, options = {}) {
  const defaults = options.defaults ?? DEFAULTS;
  const params = new URLSearchParams();
  for (const key of KEYS) {
    if (key === "charts") {
      const charts = state.charts ?? defaults.charts;
      if (!sameCharts(charts, defaults.charts)) params.set("charts", charts.join(","));
      continue;
    }
    const value = state[key] ?? null;
    if (value !== null && value !== defaults[key]) params.set(key, value);
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

/** Two states are the same when the same link would produce both. */
export function sameState(left, right, options = {}) {
  return writeSearch(left, options) === writeSearch(right, options);
}
