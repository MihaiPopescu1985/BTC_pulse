// The charts an article asks for.
//
// An article writes a fenced `chart` block holding JSON -- which chart, over
// which days -- and the block is replaced by the chart after the Markdown is
// rendered. It never writes an ECharts option: the builders in plots.js are
// the same ones the dashboard uses, so a figure in an article and the chart it
// links to cannot come to disagree about what they are drawing.
//
// A chart here does not zoom. The period is the author's: it is part of the
// sentence around it, and a reader who wants to move it follows the link under
// the figure to the dashboard, where moving it is the point.

import { ArticleError } from "./article-numbers.js";
import { escaped } from "./articles.js";
import { bucketCounts, pickDetail, pointsFor } from "./buckets.js";
import { at, bandsChart, compact, grouped, lineChart, token } from "./plots.js";
import { writeSearch } from "./url-state.js";

const BLOCK = /<pre><code class="language-chart">([\s\S]*?)<\/code><\/pre>/g;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const MS_PER_DAY = 86400000;

export const CHART_NAMES = ["price", "amounts", "bands"];
const KEYS = ["chart", "from", "to", "scale"];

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
  for (const key of Object.keys(spec)) {
    if (!KEYS.includes(key)) {
      throw new ArticleError(`${where}: "${key}" is not something a chart block says. `
        + `It may say ${KEYS.join(", ")}.`);
    }
  }
  if (!CHART_NAMES.includes(spec.chart)) {
    throw new ArticleError(`${where}: "${spec.chart}" is not a chart. `
      + `There are ${CHART_NAMES.join(", ")}.`);
  }
  for (const end of ["from", "to"]) {
    if (spec[end] !== undefined && !DAY.test(spec[end])) {
      throw new ArticleError(`${where}: "${spec[end]}" is not a day.`);
    }
  }
  if (spec.from && spec.to && spec.from > spec.to) {
    throw new ArticleError(`${where}: ${spec.from} is after ${spec.to}.`);
  }
  if (spec.scale !== undefined) {
    if (spec.chart === "bands") {
      // Not a quibble: the bands are shares of a whole and run nought to a
      // hundred whatever is asked for, so a scale here would be ignored.
      throw new ArticleError(`${where}: the bands are percentages and have no scale.`);
    }
    if (spec.scale !== "log" && spec.scale !== "linear") {
      throw new ArticleError(`${where}: "${spec.scale}" is not a scale. There are log, linear.`);
    }
  }
  return { chart: spec.chart, from: spec.from ?? null, to: spec.to ?? null, scale: spec.scale ?? "log" };
}

const PERIOD = { day: "day", week: "week", month: "month" };

/**
 * One chart, as an option to draw and a line saying what it is.
 *
 * @param {object} spec        from readChartSpec
 * @param {object} published   what loadPublished returned
 * @param {{width: number}} where it is being drawn
 */
export function figureFor(spec, published, { width = 900 } = {}) {
  const first = spec.chart === "price" ? published.price[0].date : published.bands.rows[0].date;
  const from = spec.from ?? first;
  const to = spec.to ?? published.coverage.through;
  const view = { from: at(from), to: at(to), width };
  const when = `${from} to ${to}`;
  const inWindow = (row) => row.date >= from && row.date <= to;

  if (spec.chart === "price") {
    const rows = published.price.filter(inWindow);
    return {
      option: lineChart({
        data: rows.map((row) => [at(row.date), row.close]),
        colour: token("--accent"),
        format: (value) => `$${compact(value)}`,
        unit: (value) => `$${grouped.format(value)}`,
        view, scale: spec.scale, zoom: false,
      }),
      about: `Daily close in US dollars, ${when} (UTC), ${spec.scale} scale.`,
      empty: rows.length === 0,
    };
  }
  if (spec.chart === "amounts") {
    const rows = published.amounts
      .filter((row) => inWindow(row) && (spec.scale === "linear" || row.amount > 0));
    return {
      option: lineChart({
        data: rows.map((row) => [at(row.date), row.amount]),
        colour: token("--ink"),
        format: compact,
        unit: (value) => `${compact(value)} BTC`,
        view, scale: spec.scale, zoom: false,
      }),
      about: `Value of transaction outputs summed per UTC day, in BTC, ${when}, `
        + `${spec.scale} scale.`,
      empty: rows.length === 0,
    };
  }
  // The stack holds the window, bucketed, and never the whole history: spike
  // 1.3 measured the all-days version at 193 ms a frame.
  const detail = pickDetail((view.to - view.from) / MS_PER_DAY);
  const rows = published.bands.rows.filter(inWindow);
  const buckets = bucketCounts(rows, detail);
  return {
    option: bandsChart({ labels: published.bands.labels, buckets, view, zoom: false }),
    about: `Share of main-chain transactions per UTC ${PERIOD[detail]}, by output value, `
      + `${when}. ${grouped.format(pointsFor(buckets, published.bands.labels.length))} points.`,
    empty: rows.length === 0,
  };
}

/** Where on the dashboard the same window can be moved about. */
export function dashboardLink(spec, commit) {
  return `index.html${writeSearch({
    from: spec.from, to: spec.to, charts: [spec.chart],
    scale: spec.chart === "bands" ? null : spec.scale, data: commit,
  })}`;
}

/**
 * Every chart block in rendered HTML replaced by a figure, with the options to
 * draw into them.
 *
 * The HTML comes back whole rather than the figures being inserted one by one:
 * the page writes it in a single assignment, and nothing here touches the
 * document.
 */
export function chartBlocks(html, { published, commit = null, width = 900 } = {}) {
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
    const built = figureFor(spec, published, { width });
    if (built.empty) {
      return instead(`the datasets hold no ${spec.chart} between `
        + `${spec.from ?? "the first day"} and ${spec.to ?? "the last"}.`);
    }
    figures.push({ id, spec, option: built.option });
    const link = escaped(dashboardLink(spec, commit));
    // The stack needs the extra height its legend takes.
    const kind = spec.chart === "bands" ? "figure stacked" : "figure";
    return `<figure class="${kind}">`
      + `<div class="plot" id="${id}"></div>`
      + `<p class="sub">${escaped(built.about)} `
      + `<a href="${link}">See it on the dashboard</a>.</p>`
      + `</figure>`;
  });
  return { html: written, figures };
}
