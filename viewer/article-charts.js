// The charts an article asks for.
//
// An article writes a fenced `chart` block holding JSON -- which chart, over
// which days -- and the block is replaced by the chart after the Markdown is
// rendered. It never writes an ECharts option: the builders in plots.js are
// the same ones the dashboard uses, so a figure in an article and the chart it
// links to cannot come to disagree about what they are drawing.
//
// A chart is drawn from one of two places. One from the *datasets* shows the
// data as it stands while the page is open, so the author's period is part of
// the sentence around it and the figure carries a link to the same window on
// the dashboard, where moving it is the point. One from the article's own
// *results* shows a figure measured once, offline: there is no window to move,
// because the window is the one the analysis ran over, and no dashboard chart
// that shows the same thing, so it carries no link.
//
// Neither of them zooms. A wheel over an inside zoom is a wheel the page does
// not scroll with, and a reader scrolling past a figure has not asked to
// change its period. The stronger reason arrived later and is in
// `GUIDELINES.md`: the caption names a span, so a figure that can be moved
// stops being the one the sentence beside it describes.
//
// **What a figure says is separable from what it is drawn in.** `about` is a
// sentence about the spec and the data; `option` is the drawing, and only the
// drawing reads the design tokens, which resolve against a live element and so
// need a browser. `option` is therefore a getter everywhere in this file: ask
// for the caption and no token is ever read, which is what lets an article's
// page be written offline by this same code.

import { ArticleError, escaped } from "./articles.js";
import { bucketCounts, pickDetail, pointsFor } from "./buckets.js";
import { at, bandsChart, compact, grouped, lineChart, token } from "./plots.js";
import {
  acfChart, agreed, agreementChart, callsChart, gained, gainsChart, histogramChart, lengthsChart, momentsChart, neededChart, newsChart, nextDayChart, pairsChart, sharesChart, signed, stormChart, times,
  triesChart, WEEKDAYS, weekdaysChart, yearsChart,
} from "./result-plots.js";
import { DEFAULTS, writeSearch } from "./url-state.js";

const BLOCK = /<pre><code class="language-chart">([\s\S]*?)<\/code><\/pre>/g;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const MS_PER_DAY = 86400000;

/** Drawn from the published datasets, as they stand now. */
export const CHART_NAMES = ["price", "amounts", "bands"];
/** Drawn from the article's own results, as they were measured. */
export const RESULT_CHARTS = ["distribution", "acf", "volatility", "shares", "years", "lengths", "needed", "tries", "calls", "weekdays", "agreement", "pairs", "nextday", "gains", "felt", "storm", "moments", "news"];
/** Which series an `acf` block may ask for, by the name the analysis gave it. */
export const ACF_SERIES = ["returns", "absolute_returns"];

/** What about the price a `nextday` or a `gains` chart is about. */
export const PRICE_SIDES = { how_far: "how far the price travels", which_way: "which way the price goes" };

/** Which force a `felt` chart is about, by the name the analysis gave it. */
export const FORCES = { market: "the market's force", chain: "the network's force" };

const ALL = [...CHART_NAMES, ...RESULT_CHARTS];

const an = (word) => (/^[aeiou]/.test(word) ? "an" : "a");

// Per chart, because they do not take the same things: a window means nothing
// to a histogram, and a histogram's curve means nothing to the price. `bands`
// is listed with a `scale` it does not have so that asking for one gets the
// reason rather than a list of keys.
const KEYS = {
  price: ["chart", "from", "to", "scale"],
  amounts: ["chart", "from", "to", "scale"],
  bands: ["chart", "from", "to", "scale"],
  distribution: ["chart", "scale"],
  acf: ["chart", "of"],
  volatility: ["chart", "scale"],
  shares: ["chart"],
  years: ["chart"],
  lengths: ["chart"],
  needed: ["chart"],
  tries: ["chart"],
  calls: ["chart"],
  weekdays: ["chart"],
  agreement: ["chart"],
  pairs: ["chart"],
  nextday: ["chart", "of"],
  gains: ["chart", "of"],
  felt: ["chart", "of"],
  storm: ["chart"],
  moments: ["chart"],
  news: ["chart"],
};

const FENCE = /```chart\n([\s\S]*?)```/g;

/**
 * Whether the Markdown asks for a chart drawn from the article's results.
 *
 * Read off the text rather than the rendered HTML because the results have to
 * be in hand before anything is rendered. A block that is not JSON does not
 * count towards this: it cannot be drawn either way, and it is reported where
 * it stands.
 */
export function needsResults(markdown) {
  return asksFor(markdown, RESULT_CHARTS);
}

/** Whether the Markdown asks for a chart drawn from the published datasets. */
export function needsDatasets(markdown) {
  return asksFor(markdown, CHART_NAMES);
}

function asksFor(markdown, names) {
  for (const [, source] of String(markdown).matchAll(FENCE)) {
    let spec = null;
    try {
      spec = JSON.parse(source);
    } catch {
      continue;
    }
    if (spec !== null && typeof spec === "object" && names.includes(spec.chart)) {
      return true;
    }
  }
  return false;
}

/** Every fenced `chart` block in rendered HTML, with what it holds. */
export function findBlocks(html) {
  return [...String(html).matchAll(BLOCK)].map((found) => ({
    whole: found[0],
    // Rendered code is escaped -- a JSON quote arrives as &quot; -- so it is
    // read back as the text the author typed before anything parses it.
    source: found[1].replace(/&(?:amp|#39|quot|lt|gt);/g,
      (entity) => ({ "&amp;": "&", "&#39;": "'", "&quot;": '"', "&lt;": "<", "&gt;": ">" }[entity])),
  }));
}

/**
 * One block's JSON, checked. A key the page does not know is a failure, the
 * same as in an article's header: a `scale` misspelt as `scales` would draw a
 * log chart under a sentence about differences and say nothing.
 */
export function readChartSpec(source, where = "a chart block") {
  let spec;
  try {
    spec = JSON.parse(source);
  } catch (thrown) {
    throw new ArticleError(`${where} is not JSON: ${thrown.message}`);
  }
  if (spec === null || typeof spec !== "object" || Array.isArray(spec)) {
    throw new ArticleError(`${where} is not a set of keys and values.`);
  }
  if (!ALL.includes(spec.chart)) {
    throw new ArticleError(`${where}: "${spec.chart}" is not a chart. `
      + `There are ${ALL.join(", ")}.`);
  }
  const allowed = KEYS[spec.chart];
  for (const key of Object.keys(spec)) {
    if (!allowed.includes(key)) {
      throw new ArticleError(`${where}: "${key}" is not something ${an(spec.chart)} `
        + `${spec.chart} block says. It may say ${allowed.join(", ")}.`);
    }
  }
  if (RESULT_CHARTS.includes(spec.chart)) return readResultSpec(spec, where);
  for (const end of ["from", "to"]) {
    if (spec[end] !== undefined && !DAY.test(spec[end])) {
      throw new ArticleError(`${where}: "${spec[end]}" is not a day.`);
    }
  }
  if (spec.from && spec.to && spec.from > spec.to) {
    throw new ArticleError(`${where}: ${spec.from} is after ${spec.to}.`);
  }
  if (spec.scale !== undefined) {
    if (spec.scale !== "log" && spec.scale !== "linear") {
      throw new ArticleError(`${where}: "${spec.scale}" is not a scale. There are log, linear.`);
    }
  }
  return { chart: spec.chart, from: spec.from ?? null, to: spec.to ?? null, scale: spec.scale ?? "log" };
}

/**
 * A block asking for a figure the analysis measured, checked.
 *
 * These take no window: it is the one the analysis ran over, and an article
 * that wants another one runs the analysis again rather than asking the page
 * to crop what was measured.
 */
function readResultSpec(spec, where) {
  if (spec.chart === "acf") {
    if (spec.of === undefined) {
      throw new ArticleError(`${where}: an acf block says which series, as "of". `
        + `There are ${ACF_SERIES.join(", ")}.`);
    }
    if (!ACF_SERIES.includes(spec.of)) {
      throw new ArticleError(`${where}: "${spec.of}" is not a series an acf is measured on. `
        + `There are ${ACF_SERIES.join(", ")}.`);
    }
    return { chart: "acf", of: spec.of };
  }
  if (["nextday", "gains"].includes(spec.chart)) {
    if (!Object.hasOwn(PRICE_SIDES, spec.of ?? "")) {
      throw new ArticleError(`${where}: a ${spec.chart} block says what about the price, as "of". `
        + `There are ${Object.keys(PRICE_SIDES).join(", ")}.`);
    }
    return { chart: spec.chart, of: spec.of };
  }
  if (spec.chart === "felt") {
    if (!Object.hasOwn(FORCES, spec.of ?? "")) {
      throw new ArticleError(`${where}: a felt block says which force, as "of". `
        + `There are ${Object.keys(FORCES).join(", ")}.`);
    }
    return { chart: spec.chart, of: spec.of };
  }
  if (["shares", "years", "lengths", "needed", "tries", "calls", "weekdays", "agreement", "pairs", "storm", "moments", "news"].includes(spec.chart)) return { chart: spec.chart };
  if (spec.scale !== undefined && spec.scale !== "log" && spec.scale !== "linear") {
    throw new ArticleError(`${where}: "${spec.scale}" is not a scale. There are log, linear.`);
  }
  // Linear, where a time series defaults to log: a density and a percentage
  // both sit inside one order of magnitude, and a log axis of either hides the
  // shape that is the reason for drawing it.
  return { chart: spec.chart, scale: spec.scale ?? "linear" };
}

const PERIOD = { day: "day", week: "week", month: "month" };

/**
 * One chart, as an option to draw and a line saying what it is.
 *
 * @param {object} spec  from readChartSpec
 * @param {{published: object, results: ?object}} sources  the datasets as they
 *   stand, and the figures this article measured; a chart reads one or the other
 * @param {{width: number}} where it is being drawn
 */
export function figureFor(spec, { published, results = null } = {}, { width = 900 } = {}) {
  if (RESULT_CHARTS.includes(spec.chart)) return resultFigure(spec, results, { width });
  return datasetFigure(spec, datasetSeries(spec, published), { width });
}

/**
 * What a chart of the datasets draws, apart from the drawing of it.
 *
 * A figure reduces far more than it shows: eight bands over seventeen years
 * are 6552 rows on the way in and a few hundred buckets on the way out. A page
 * that must carry its own evidence carries what is shown, so the reduction has
 * to be a step with a name rather than something that happens inside the
 * drawing.
 *
 * The window is resolved here too, which is what lets the result be carried on
 * its own: `from` and `to` stop depending on a series this page may no longer
 * hold the whole of.
 *
 * @returns {object} plain JSON -- no dates, no functions, nothing resolved
 *   against a document
 */
export function datasetSeries(spec, published) {
  const first = spec.chart === "price" ? published.price[0].date : published.bands.rows[0].date;
  const from = spec.from ?? first;
  const to = spec.to ?? published.coverage.through;
  const inWindow = (row) => row.date >= from && row.date <= to;

  if (spec.chart === "price") {
    return {
      chart: "price",
      from,
      to,
      points: published.price.filter(inWindow).map((row) => [row.date, row.close]),
    };
  }
  if (spec.chart === "amounts") {
    return {
      chart: "amounts",
      from,
      to,
      points: published.amounts
        .filter((row) => inWindow(row) && (spec.scale === "linear" || row.amount > 0))
        .map((row) => [row.date, row.amount]),
    };
  }
  // The bands hold the window, bucketed, and never the whole history: spike
  // 1.3 measured the all-days version at 193 ms a frame. Which period that is
  // depends on how long the window is and on nothing else, so it is decided
  // here and carried, rather than worked out again wherever this is drawn.
  const detail = pickDetail((at(to) - at(from)) / MS_PER_DAY);
  return {
    chart: "bands",
    from,
    to,
    detail,
    labels: published.bands.labels,
    buckets: bucketCounts(published.bands.rows.filter(inWindow), detail),
  };
}

/** That data, drawn, and the line saying what it is. */
export function datasetFigure(spec, series, { width = 900 } = {}) {
  const { from, to } = series;
  const view = { from: at(from), to: at(to), width };
  const when = `${from} to ${to}`;

  if (series.chart === "price") {
    return {
      get option() {
        return lineChart({
          data: series.points.map(([date, close]) => [at(date), close]),
          colour: token("--accent"),
          format: compact,
          unit: (value) => `${grouped.format(value)} USDT`,
          view, scale: spec.scale, zoom: false,
        });
      },
      about: `Daily close in USDT, ${when} (UTC), ${spec.scale} scale.`,
      empty: series.points.length === 0,
    };
  }
  if (series.chart === "amounts") {
    return {
      get option() {
        return lineChart({
          data: series.points.map(([date, amount]) => [at(date), amount]),
          colour: token("--ink"),
          format: compact,
          unit: (value) => `${compact(value)} BTC`,
          view, scale: spec.scale, zoom: false,
        });
      },
      about: `Value of transaction outputs summed per UTC day, in BTC, ${when}, `
        + `${spec.scale} scale.`,
      empty: series.points.length === 0,
    };
  }
  return {
    get option() {
      return bandsChart({
        labels: series.labels, buckets: series.buckets, view, scale: spec.scale, zoom: false,
      });
    },
    // The period is part of the measure, not decoration: these are counts, so
    // the same data bucketed by week and by month gives different numbers.
    about: `Main-chain transactions per UTC ${PERIOD[series.detail]}, in eight bands by output `
      + `value, ${when}, ${spec.scale} scale. `
      + `${grouped.format(pointsFor(series.buckets, series.labels.length))} points.`,
    empty: series.buckets.length === 0,
  };
}

// Said instead of a chart, so a reader is told what is missing rather than
// shown a gap. An article whose results do not hold what its text asks for is
// an authoring mistake, and the tests catch it before a reader does.
const missing = (what) => ({ option: null, about: "", empty: true, why: what });

/** One chart drawn from the figures the article's own analysis measured. */
function resultFigure(spec, results, { width }) {
  if (results === null) {
    return missing(`this article cites no results, and ${spec.chart} is drawn from them.`);
  }
  const { charts, meta } = results;
  const over = `${meta.n} days to ${meta.last_day} (UTC)`;

  if (spec.chart === "distribution") {
    const found = charts.distribution;
    if (!found) return missing("its results hold no distribution.");
    const { density, edges, normal, student_t: studentT } = found;
    if (!Array.isArray(density) || !Array.isArray(edges) || edges.length !== density.length + 1) {
      return missing(`its distribution holds ${density?.length} bins and ${edges?.length} edges, `
        + "where there is one more edge than there are bins.");
    }
    // The fitted curve that holds is drawn solid and the one that does not is
    // dashed, so the picture says which is the reference and which is the claim.
    const curves = [
      ...(studentT ? [{ name: "Student-t", values: studentT, said: "a fitted Student-t" }] : []),
      ...(normal ? [{ name: "normal", values: normal, dashed: true, said: "a normal" }] : []),
    ];
    // Short in the legend, where there is room for a word, and spelt out in
    // the sentence under it, where there is room for a clause.
    const said = curves.map((one) => one.said).join(" and ");
    return {
      get option() {
        return histogramChart({ edges, density, curves, scale: spec.scale, width });
      },
      about: `Density of daily log returns in ${density.length} bins, over ${over}`
        + `${curves.length > 0 ? `, with ${said} over it` : ""}`
        + `. ${spec.scale === "log" ? "Log" : "Linear"} scale.`,
      empty: density.length === 0,
      why: "its distribution holds no bins.",
      legend: true,
    };
  }

  if (spec.chart === "acf") {
    const points = charts[`acf_${spec.of}`];
    if (!Array.isArray(points) || points.length === 0) {
      return missing(`its results hold no autocorrelation of ${spec.of.replace("_", " ")}.`);
    }
    const lags = points.map(([lag]) => lag);
    return {
      get option() {
        return acfChart({ points, width });
      },
      about: `Autocorrelation of daily ${spec.of.replace("_", " ")} at lags `
        + `${Math.min(...lags)} to ${Math.max(...lags)}, over ${over}. The dashed lines are `
        + "the 95% band: a stem reaching past them is not explained by chance alone.",
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "shares") {
    const { of, groups } = charts.shares ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0) {
      return missing("its results hold no shares.");
    }
    // The counts are in the caption: a share of a hundred and a share of three
    // are drawn the same, and only one of them means much.
    const counts = groups.map(([name, counted, total]) => `${name}: ${counted} of ${total}`);
    return {
      get option() {
        return sharesChart({ groups, width });
      },
      about: `Share of ${of}. ${counts.join(". ")}.`,
      empty: false,
    };
  }

  if (spec.chart === "years") {
    const { of, groups, line } = charts.years ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0 || line?.length !== groups.length) {
      return missing("its results hold no yearly sizes with a line through them.");
    }
    const sizes = groups.map(([name, value]) => `${name}: ${(value * 100).toFixed(1)}%`);
    return {
      get option() {
        return yearsChart({ groups, line, width });
      },
      about: `The size of ${of}. ${sizes.join(". ")}. The dashed line is the one fitted `
        + "through them.",
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "lengths") {
    const { of, groups, line } = charts.lengths ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0 || line?.length !== groups.length) {
      return missing("its results hold no gaps by length with what luck leaves of them.");
    }
    const points = (share) => (share * 100).toFixed(1);
    const sizes = groups.map(([name, share], k) => `${name}: ${points(share)} (${points(line[k])})`);
    return {
      get option() {
        return lengthsChart({ groups, line, width });
      },
      about: `Mean ${of}, in points. In brackets and as the dashed line, the gap luck alone `
        + `leaves. ${sizes.join(". ")}.`,
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "needed") {
    const { of, groups, kinds, asked, least } = charts.needed ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values]) => values.length === kinds?.length)) {
      return missing("its results hold no needed shares for each kind of predictor.");
    }
    const share = (value) => (value <= least ? `${least}% or less` : `${value}%`);
    const rows = groups.map(([name, values]) =>
      `${name} ahead: ${values.map((value, k) => `${share(value)} (${kinds[k]})`).join(", ")}`);
    return {
      get option() {
        return neededChart({ groups, kinds, asked, least, width });
      },
      about: `Share of ${of}. ${rows.join(". ")}. The dashed line is at ${asked}%.`,
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "tries") {
    const { of, groups, kinds, note } = charts.tries ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values]) => values.length === kinds?.length)) {
      return missing("its results hold no money by number of tries for each kind.");
    }
    const lines = groups.map(([name, values]) =>
      `${name}: ${values.map((value, k) => `${times(value)} (${kinds[k]})`).join(", ")}`);
    return {
      get option() {
        return triesChart({ groups, kinds, width });
      },
      about: `Money at the end for each 1 that holding bitcoin ends with, log scale: ${of}. `
        + `${lines.join(". ")}. ${note}. The dashed line is holding.`,
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "calls") {
    const { of, groups, kinds } = charts.calls ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values]) => values.length === kinds?.length)) {
      return missing("its results hold no share of large days after each call.");
    }
    const lines = groups.map(([name, values]) =>
      `${name}: ${values.map((value, k) => `${Math.round(value)}% (${kinds[k]})`).join(", ")}`);
    return {
      get option() {
        return callsChart({ groups, kinds, width });
      },
      about: `How often a day moved more than usual, after each call of the rule: ${of}. `
        + `${lines.join(". ")}. The dashed line is half of the days.`,
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "nextday") {
    const { of, kinds, size, groups: sides } = charts.nextday ?? {};
    const groups = sides?.[spec.of];
    if (!of || !size || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values]) => values.length === kinds?.length)) {
      return missing("its results hold no figures for the next day.");
    }
    const lines = groups.map(([name, values]) =>
      `${name}: ${values.map(agreed).join(", ")}`);
    return {
      get option() {
        return nextDayChart({ groups, kinds, size, width });
      },
      about: `The chain and ${PRICE_SIDES[spec.of]}: ${of}. 0 is no relation and 1 is a perfect one. `
        + `The figures are for ${kinds.join("; ")}. ${lines.join(". ")}. The dashed lines, at \u2212${size} and ${size}, are where a relation begins to matter.`,
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "felt") {
    const { kinds, size, groups: forces } = charts.felt ?? {};
    const groups = forces?.[spec.of];
    if (!size || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values]) => values.length === kinds?.length)) {
      return missing("its results do not say who feels this force.");
    }
    const lines = groups.map(([name, values]) =>
      `${name}: ${values.map(agreed).join(", ")}`);
    return {
      get option() {
        return nextDayChart({ groups, kinds, size, width });
      },
      about: `How strongly each measure feels ${FORCES[spec.of]}. 0 is not at all and 1 is completely; `
        + `below 0 the measure falls when the force is strong. The figures are for ${kinds.join("; ")}. `
        + `${lines.join(". ")}. The dashed lines, at \u2212${size} and ${size}, are where we say that a measure feels it.`,
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "storm") {
    const { storms, values, ordinary } = charts.storm ?? {};
    if (!storms || !ordinary || !Array.isArray(values) || values.length < 15 || values.length % 2 === 0) {
      return missing("its results hold no average storm.");
    }
    const peak = (values.length - 1) / 2;
    const week = (from) => values.slice(from, from + 7).map(Math.round).join(", ");
    return {
      get option() {
        return stormChart({ values, ordinary, width });
      },
      about: `The average strength of the days around the peak of ${storms} storms, from ${peak} days before to `
        + `${peak} days after. 100 is the strongest. The seven days before the peak: ${week(peak - 7)}. The peak: `
        + `${Math.round(values[peak])}. The seven days after: ${week(peak + 1)}. The dashed line, at ${ordinary}, is an ordinary day.`,
      empty: false,
      legend: false,
    };
  }

  if (spec.chart === "moments") {
    const { first, last, near, sides } = charts.moments ?? {};
    if (!first || !last || !near || !sides?.market?.length || !sides?.chain?.length) {
      return missing("its results hold no strange moments.");
    }
    const byYear = (days) => {
      const years = new Map();
      for (let year = Number(first.slice(0, 4)); year <= Number(last.slice(0, 4)); year += 1) years.set(String(year), 0);
      for (const [day] of days) years.set(day.slice(0, 4), years.get(day.slice(0, 4)) + 1);
      return [...years].map(([year, count]) => `${year}: ${count}`).join(", ");
    };
    const matches = (days) => days.filter(([, match]) => match).map(([day]) => day).join(", ") || "none";
    return {
      get option() {
        return momentsChart({ first, last, near, sides, width });
      },
      about: `The strangest moments of the market (${sides.market.length}) and of the chain (${sides.chain.length}), `
        + `from ${first} to ${last}. Each line is one moment. The market, by year: ${byYear(sides.market)}. The chain, `
        + `by year: ${byYear(sides.chain)}. At most ${near} days from a moment of the other side: `
        + `market ${matches(sides.market)}; chain ${matches(sides.chain)}.`,
      empty: false,
      legend: false,
    };
  }

  if (spec.chart === "news") {
    const { kinds, days_before: before, pairs, groups } = charts.news ?? {};
    if (!before || !pairs || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, days]) => days.length === kinds?.length)) {
      return missing("its results do not say how much news there was.");
    }
    const lines = groups.map(([many, days]) => `${many}: ${days.join(", ")}`);
    return {
      get option() {
        return newsChart({ groups, kinds, width });
      },
      about: `How many of the ${pairs} days of each kind had no news that counts in the ${before} days before them, `
        + `one entry, two, and so on. The figures are for ${kinds.join("; ")}. ${lines.join(". ")}.`,
      empty: false,
      legend: false,
    };
  }

  if (spec.chart === "gains") {
    const { of, size, groups: sides } = charts.gains ?? {};
    const groups = sides?.[spec.of];
    if (!of || !size || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values]) => values.length === 3)) {
      return missing("its results hold no gains.");
    }
    const lines = groups.map(([name, [low, gain, high]]) =>
      `${name}: ${gained(gain)} (${gained(low)} to ${gained(high)})`);
    return {
      get option() {
        return gainsChart({ groups, size, width });
      },
      about: `Predicting ${PRICE_SIDES[spec.of]} the next day: ${of}. By how much the error gets smaller when `
        + `the prediction also knows this, and the range in brackets. Below 0% it gets larger. ${lines.join(". ")}. `
        + `The dashed line, at ${gained(size)}, is where a gain begins to matter.`,
      empty: false,
      legend: true,
    };
  }

  if (spec.chart === "weekdays") {
    const { of, groups } = charts.weekdays ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values]) => values.length === WEEKDAYS.length)) {
      return missing("its results hold no seven days for each measure.");
    }
    const lines = groups.map(([name, values]) =>
      `${name}: ${values.map((value, k) => `${WEEKDAYS[k]} ${signed(value)}`).join(", ")}`);
    return {
      get option() {
        return weekdaysChart({ groups, width });
      },
      about: `Each day against the average of its own week, in percent: ${of}. `
        + `${lines.join(". ")}.`,
      empty: false,
      // No legend, but four small charts need the height of one that has it.
      legend: true,
    };
  }

  if (spec.chart === "agreement") {
    const { of, lengths, groups } = charts.agreement ?? {};
    if (!of || !Array.isArray(groups) || groups.length === 0
      || !groups.every(([, values, present]) =>
        values.length === lengths?.length && lengths.includes(present))) {
      return missing("its results hold no agreement for each length.");
    }
    const lines = groups.map(([name, values, present]) => `${name}, now ${present} days: `
      + values.map((value, k) => `${lengths[k]} days ${agreed(value)}`).join(", "));
    return {
      get option() {
        return agreementChart({ lengths, groups, width });
      },
      about: `Agreement of ${of}, by how many days back. 1 is perfect and 0 says nothing. `
        + `${lines.join(". ")}.`,
      empty: false,
      // Small charts, two to a row, and every row needs its own height.
      rows: Math.ceil(groups.length / 2),
    };
  }

  if (spec.chart === "pairs") {
    const { of, edges, counts, close } = charts.pairs ?? {};
    if (!of || !Array.isArray(counts) || counts.length === 0
      || edges?.length !== counts.length + 1 || !edges.includes(close)) {
      return missing("its results hold no count of pairs by how alike they are.");
    }
    const bars = counts.map((count, k) => `${edges[k]} to ${edges[k + 1]}: ${count}`);
    return {
      get option() {
        return pairsChart({ edges, counts, close, width });
      },
      about: `How many pairs are how alike: ${of}. 0 is nothing in common and 1 is the same. `
        + `${bars.join(", ")}.`,
      empty: false,
    };
  }

  const rows = charts.volatility_30d;
  if (!Array.isArray(rows) || rows.length === 0) {
    return missing("its results hold no volatility series.");
  }
  // The window is the analysis's choice and the subtitle has to name it, so it
  // is read from the results rather than assumed from the key.
  const window = results.numbers?.volatility_window_days;
  if (window === undefined) {
    return missing("its results do not say how long the volatility window is "
      + "(numbers.volatility_window_days).");
  }
  const view = { from: at(rows[0][0]), to: at(rows[rows.length - 1][0]), width };
  return {
    get option() {
      return lineChart({
        data: rows.map(([day, value]) => [at(day), value * 100]),
      colour: token("--accent"),
      format: (value) => `${grouped.format(value)}%`,
      unit: (value) => `${value.toFixed(1)}%`,
        view, scale: spec.scale, zoom: false,
      });
    },
    about: `Annualised volatility of daily log returns over a ${window}-day window, `
      + `${rows[0][0]} to ${rows[rows.length - 1][0]} (UTC), ${spec.scale} scale.`,
    empty: false,
  };
}

/**
 * Where the same window can be moved about: the dashboard for the price, which
 * hands the other charts to the explorer. The chart is always named, because
 * the link is frozen with its article and the default is not.
 */
export function dashboardLink(spec, commit, { viewer = "" } = {}) {
  return `${viewer}index.html${writeSearch({
    from: spec.from, to: spec.to, charts: [spec.chart],
    scale: spec.chart === "bands" ? null : spec.scale, data: commit,
  }, { defaults: { ...DEFAULTS, charts: null } })}`;
}

/**
 * Every chart block in rendered HTML replaced by a figure, with the options to
 * draw into them.
 *
 * The HTML comes back whole rather than the figures being inserted one by one:
 * the page writes it in a single assignment, and nothing here touches the
 * document.
 */
export function chartBlocks(html, {
  published, results = null, commit = null, width = 900, viewer = "",
} = {}) {
  const sources = { published, results };
  const figures = [];
  let seen = 0;
  const written = String(html).replace(BLOCK, (whole) => {
    const [{ source }] = findBlocks(whole);
    seen += 1;
    const id = `figure-${seen}`;
    // Said in the prose, where the chart would have been. A blank space where
    // a figure belongs is the one outcome a reader cannot act on.
    const instead = (what) => `<p class="problem">This chart could not be drawn: ${escaped(what)}</p>`;
    let spec;
    try {
      spec = readChartSpec(source, `chart block ${seen}`);
    } catch (thrown) {
      return instead(thrown.message);
    }
    const built = figureFor(spec, sources, { width });
    if (built.empty) {
      return instead(built.why ?? `the datasets hold no ${spec.chart} between `
        + `${spec.from ?? "the first day"} and ${spec.to ?? "the last"}.`);
    }
    // Lazy, like `option` above and for the same reason: a generator writing
    // this markup offline wants the caption and nothing else, and building the
    // option is what reaches for the design tokens, which resolve only against
    // a live element. The page rebuilds from the spec anyway, at the width the
    // column turned out to have, so nothing eager here was ever used.
    figures.push({
      id,
      spec,
      get option() {
        return figureFor(spec, sources, { width }).option;
      },
    });
    // A chart with a legend needs the height the legend takes off the plot.
    const kind = built.rows > 2 ? "figure taller"
      : spec.chart === "bands" || built.legend ? "figure tall" : "figure";
    // A figure measured offline has no window to move and no chart on the
    // dashboard that shows the same thing, so it is not offered one.
    const link = RESULT_CHARTS.includes(spec.chart)
      ? ""
      : ` <a href="${escaped(dashboardLink(spec, commit, { viewer }))}">See it on the dashboard</a>.`;
    return `<figure class="${kind}">`
      + `<div class="plot" id="${id}" role="img" aria-label="${escaped(built.about)}"></div>`
      + `<p class="sub">${escaped(built.about)}${link}</p>`
      + `</figure>`;
  });
  return { html: written, figures };
}
