import test from "node:test";
import assert from "node:assert/strict";

import {
  ACF_SERIES, CHART_NAMES, RESULT_CHARTS, dashboardLink, figureFor, findBlocks, needsResults,
  readChartSpec,
} from "../article-charts.js";

const rendered = (json) => `<p>Before.</p>\n<pre><code class="language-chart">${json}\n</code></pre>\n<p>After.</p>\n`;

test("a fenced chart block is found, and ordinary code is not", () => {
  const html = `${rendered("{&quot;chart&quot;: &quot;price&quot;}")}`
    + '<pre><code class="language-js">chart()</code></pre>'
    + "<pre><code>plain</code></pre>";
  const found = findBlocks(html);
  assert.equal(found.length, 1);
  assert.equal(found[0].source.trim(), '{"chart": "price"}');
});

test("marked's escaping is undone before the JSON is read", () => {
  // The whole reason this is not JSON.parse on the raw match: a rendered
  // quote is &quot; and nothing parses that.
  const [block] = findBlocks(rendered('{&quot;chart&quot;: &quot;bands&quot;, &quot;from&quot;: &quot;2024-01-01&quot;}'));
  assert.deepEqual(readChartSpec(block.source), {
    chart: "bands", from: "2024-01-01", to: null, scale: "log",
  });
});

test("the three charts of the dashboard are three an article may ask for", () => {
  assert.deepEqual(CHART_NAMES, ["price", "amounts", "bands"]);
  for (const chart of CHART_NAMES) {
    assert.equal(readChartSpec(JSON.stringify({ chart })).chart, chart);
  }
});

test("a chart that does not exist is named back, against both families", () => {
  assert.throws(() => readChartSpec('{"chart": "histogram"}'),
    /"histogram" is not a chart.*price, amounts, bands, distribution, acf, volatility, shares, years, lengths, needed, tries, calls, weekdays, agreement, pairs, nextday, gains, felt, storm, moments, news/s);
});

test("a window is optional, and each end has to be a day", () => {
  const spec = readChartSpec('{"chart": "price", "from": "2020-02-01", "to": "2020-03-01"}');
  assert.deepEqual(spec, { chart: "price", from: "2020-02-01", to: "2020-03-01", scale: "log" });
  assert.throws(() => readChartSpec('{"chart": "price", "from": "2020"}'), /not a day/);
  assert.throws(() => readChartSpec('{"chart": "price", "from": "2021-01-01", "to": "2020-01-01"}'),
    /is after/);
});

test("a key the page does not know is a failure, and says what it could have been", () => {
  // The header rule, applied here for the same reason: a misspelt key that is
  // skipped draws a chart nobody asked for and says nothing about it.
  assert.throws(() => readChartSpec('{"chart": "price", "scales": "linear"}', "chart block 2"),
    /chart block 2: "scales" is not something a price block says.*chart, from, to, scale/s);
});

// What a chart may be asked is not the same from chart to chart: a window means
// nothing to a histogram, and a histogram's series means nothing to the price.
test("the keys a block may say are the ones that chart takes", () => {
  assert.throws(() => readChartSpec('{"chart": "distribution", "from": "2020-01-01"}'),
    /"from" is not something a distribution block says.*chart, scale/s);
  assert.throws(() => readChartSpec('{"chart": "acf", "of": "returns", "scale": "log"}'),
    /"scale" is not something an acf block says.*chart, of/s);
  assert.throws(() => readChartSpec('{"chart": "price", "of": "returns"}'),
    /"of" is not something a price block says/);
});

test("a chart drawn from the results takes no window, and defaults to a linear axis", () => {
  assert.deepEqual(RESULT_CHARTS, ["distribution", "acf", "volatility", "shares", "years", "lengths", "needed", "tries", "calls", "weekdays", "agreement", "pairs", "nextday", "gains", "felt", "storm", "moments", "news"]);
  assert.deepEqual(readChartSpec('{"chart": "distribution"}'),
    { chart: "distribution", scale: "linear" });
  assert.deepEqual(readChartSpec('{"chart": "volatility"}'),
    { chart: "volatility", scale: "linear" });
  assert.deepEqual(readChartSpec('{"chart": "distribution", "scale": "log"}'),
    { chart: "distribution", scale: "log" });
  assert.throws(() => readChartSpec('{"chart": "volatility", "scale": "ratio"}'), /not a scale/);
});

// An acf with no series is the one block that cannot be given a default: there
// is nothing to prefer between the returns and their size, and the whole point
// of the pilot is that the two answer differently.
test("an autocorrelation says which series it is of", () => {
  assert.deepEqual(ACF_SERIES, ["returns", "absolute_returns"]);
  for (const of of ACF_SERIES) {
    assert.deepEqual(readChartSpec(JSON.stringify({ chart: "acf", of })), { chart: "acf", of });
  }
  assert.throws(() => readChartSpec('{"chart": "acf"}'), /says which series, as "of"/);
  assert.throws(() => readChartSpec('{"chart": "acf", "of": "prices"}'),
    /"prices" is not a series an acf is measured on/);
});

test("a chart that does not exist is named back", () => {
  assert.throws(() => readChartSpec('{"chart": "volume"}'), /"volume" is not a chart/);
  assert.throws(() => readChartSpec('{"from": "2020-01-01"}'), /is not a chart/);
});

// The bands used to refuse a scale, when they were shares of a whole running
// nought to a hundred. They are counts now, over six orders of magnitude, and
// take a scale like every other chart with a value axis.
test("every chart with a value axis takes a scale, and only the two there are", () => {
  assert.equal(readChartSpec('{"chart": "bands", "scale": "linear"}').scale, "linear");
  assert.equal(readChartSpec('{"chart": "bands"}').scale, "log", "log unless asked otherwise");
  assert.throws(() => readChartSpec('{"chart": "bands", "scale": "ratio"}'), /not a scale/);
  assert.throws(() => readChartSpec('{"chart": "price", "scale": "ratio"}'), /not a scale/);
  assert.equal(readChartSpec('{"chart": "price", "scale": "linear"}').scale, "linear");
});

test("a block that is not JSON says so rather than drawing nothing", () => {
  assert.throws(() => readChartSpec("{chart: price}", "chart block 1"), /chart block 1 is not JSON/);
  assert.throws(() => readChartSpec('["price"]'), /not a set of keys and values/);
});

test("the link under a figure opens the same window on the dashboard, pinned", () => {
  const commit = "a".repeat(40);
  const href = dashboardLink(
    { chart: "bands", from: "2020-01-01", to: "2020-06-30", scale: "log" }, commit,
  );
  const url = new URL(href, "https://example.org/viewer/");
  assert.equal(url.pathname, "/viewer/index.html");
  assert.equal(url.searchParams.get("from"), "2020-01-01");
  assert.equal(url.searchParams.get("to"), "2020-06-30");
  assert.equal(url.searchParams.get("charts"), "bands");
  assert.equal(url.searchParams.get("data"), commit);
  // The bands have no scale, so the link does not pretend they have one.
  assert.equal(url.searchParams.get("scale"), null);
});

test("a figure with no window links to the whole history", () => {
  const href = dashboardLink({ chart: "price", from: null, to: null, scale: "log" }, null);
  assert.equal(href, "index.html?charts=price");
});

test("a linear chart says so in its link, and a log one does not", () => {
  const linear = dashboardLink({ chart: "price", from: null, to: null, scale: "linear" }, null);
  assert.match(linear, /scale=linear/);
  const log = dashboardLink({ chart: "price", from: null, to: null, scale: "log" }, null);
  assert.doesNotMatch(log, /scale=/);
});

// The page has to have the results in hand before it renders anything, so this
// reads the text rather than the HTML the text becomes.
test("an article that draws its results is told apart from one that does not", () => {
  const block = (json) => "Text.\n\n```chart\n" + json + "\n```\n";
  assert.equal(needsResults(block('{"chart": "distribution"}')), true);
  assert.equal(needsResults(block('{"chart": "acf", "of": "returns"}')), true);
  assert.equal(needsResults(block('{"chart": "price"}')), false);
  assert.equal(needsResults("Text with `#numbers.a` and no chart at all.\n"), false);
  // A block that is not JSON cannot be drawn either way, and is reported where
  // it stands rather than here.
  assert.equal(needsResults(block("{chart: distribution}")), false);
  // A fence of another kind is not a chart block.
  assert.equal(needsResults("```js\n{\"chart\": \"acf\"}\n```\n"), false);
});

// Unreachable from the page, which fetches the results before it draws: this
// is for anything else that calls the builder.
test("a result chart asked for without results says that, rather than throwing", () => {
  const built = figureFor({ chart: "distribution", scale: "linear" }, { published: null });
  assert.equal(built.empty, true);
  assert.match(built.why, /cites no results, and distribution is drawn from them/);
});

/* What a figure says, and what it is drawn in.
 *
 * `about` is a sentence about the spec and the data; `option` is the drawing,
 * and only the drawing reads the design tokens, which resolve against a live
 * element. Nothing in this file stubs a document, so these two tests are the
 * split itself rather than a description of it: the first would throw if a
 * caption ever started needing a browser, which is what would quietly stop an
 * article's page from being written offline. */

const RESULTS = {
  meta: { n: 3406, last_day: "2026-12-13", dataset_commit: "1d757a8" },
  numbers: { volatility_window_days: 30 },
  charts: {
    distribution: { density: [0.1, 0.2, 0.1], edges: [-0.3, -0.1, 0.1, 0.3], normal: [0.1, 0.2, 0.1] },
    acf_returns: [[1, 0.02], [2, -0.01], [3, 0.004]],
    volatility_30d: [["2024-01-01", 0.5], ["2024-02-01", 0.6]],
    shares: { of: "weeks that were wet, 2024 to 2025 (UTC)", groups: [["Cold", 3, 4], ["Warm", 1, 5]] },
    years: { of: "a day's rain in each year (UTC)", groups: [["2024", 0.021], ["2025", 0.014]], line: [0.02, 0.015] },
  },
};

test("a caption is written without a document", () => {
  assert.equal(typeof globalThis.document, "undefined", "this file must not stub a document");

  for (const [spec, expected] of [
    [{ chart: "distribution", scale: "linear" }, /Density of daily log returns in 3 bins/],
    [{ chart: "acf", of: "returns", scale: "linear" }, /Autocorrelation of daily returns at lags 1 to 3/],
    [{ chart: "volatility", scale: "linear" }, /over a 30-day window/],
  ]) {
    const built = figureFor(spec, { published: null, results: RESULTS });
    assert.match(built.about, expected, `${spec.chart}: caption`);
    assert.match(built.about, /3406 days to 2026-12-13|2024-01-01 to 2024-02-01/, `${spec.chart}: span`);
  }
});

test("a chart of shares says its counts, and takes no window and no scale", () => {
  assert.deepEqual(readChartSpec('{"chart": "shares"}'), { chart: "shares" });
  assert.throws(() => readChartSpec('{"chart": "shares", "scale": "log"}'),
    /"scale" is not something a shares block says/);

  const built = figureFor({ chart: "shares" }, { published: null, results: RESULTS });
  assert.equal(built.about,
    "Share of weeks that were wet, 2024 to 2025 (UTC). Cold: 3 of 4. Warm: 1 of 5.");

  const without = { ...RESULTS, charts: {} };
  assert.match(figureFor({ chart: "shares" }, { published: null, results: without }).why,
    /hold no shares/);
});

test("a chart of years says every size, and will not draw a line of another length", () => {
  assert.deepEqual(readChartSpec('{"chart": "years"}'), { chart: "years" });
  assert.throws(() => readChartSpec('{"chart": "years", "from": "2024-01-01"}'),
    /"from" is not something a years block says/);

  const built = figureFor({ chart: "years" }, { published: null, results: RESULTS });
  assert.equal(built.about, "The size of a day's rain in each year (UTC). 2024: 2.1%. 2025: 1.4%. "
    + "The dashed line is the one fitted through them.");

  const short = { ...RESULTS, charts: { years: { ...RESULTS.charts.years, line: [0.02] } } };
  assert.match(figureFor({ chart: "years" }, { published: null, results: short }).why,
    /hold no yearly sizes/);
});

test("a chart of lengths says every gap beside what luck leaves of it", () => {
  assert.deepEqual(readChartSpec('{"chart": "lengths"}'), { chart: "lengths" });
  assert.throws(() => readChartSpec('{"chart": "lengths", "scale": "log"}'),
    /"scale" is not something a lengths block says/);

  const lengths = {
    of: "gap over 3 starting days (UTC)",
    groups: [["1 week", 0.31], ["All days", 0.0856]], line: [0.311, 0.05],
  };
  const results = { ...RESULTS, charts: { lengths } };
  assert.equal(figureFor({ chart: "lengths" }, { published: null, results }).about,
    "Mean gap over 3 starting days (UTC), in points. In brackets and as the dashed line, "
    + "the gap luck alone leaves. 1 week: 31.0 (31.1). All days: 8.6 (5.0).");

  const short = { ...RESULTS, charts: { lengths: { ...lengths, line: [0.3] } } };
  assert.match(figureFor({ chart: "lengths" }, { published: null, results: short }).why,
    /hold no gaps by length/);
});

test("asking for the drawing is what needs a browser", () => {
  const built = figureFor({ chart: "acf", of: "returns", scale: "linear" },
    { published: null, results: RESULTS });

  assert.ok(built.about.length > 0, "the caption came for free");
  // Which browser global it reaches for first is not the point and has already
  // varied -- `getComputedStyle` here, `document` by another path. That it
  // reaches for one at all is the point.
  assert.throws(() => built.option, /(document|getComputedStyle) is not defined/,
    "the drawing is expected to need a browser; if this stopped being true, "
    + "the laziness in article-charts.js is no longer load-bearing");
});

// A figure's way back to the dashboard is a link like any other, so it has the
// same arithmetic to get right from an article's own folder.
test("a figure's way to the dashboard is found from the article's folder", () => {
  const spec = { chart: "price", from: "2024-01-01", to: "2024-06-01", scale: "log" };
  const href = dashboardLink(spec, null, { viewer: "../../viewer/" });
  const where = new URL(href, "https://example.test/BTC_pulse/articles/a-slug/index.html");
  assert.equal(where.pathname, "/BTC_pulse/viewer/index.html");
  assert.equal(where.searchParams.get("charts"), "price");
  assert.equal(where.searchParams.get("from"), "2024-01-01");
});

test("a chart of needed shares says each of them, and what the lowest stands for", () => {
  assert.deepEqual(readChartSpec('{"chart": "needed"}'), { chart: "needed" });
  const needed = {
    of: "periods to be right on", asked: 70, least: 50, kinds: ["on large", "on small"],
    groups: [["1 day", [50, 66]], ["28 days", [57, 77]]],
  };
  const figure = figureFor({ chart: "needed" }, { published: null, results: { ...RESULTS, charts: { needed } } });
  assert.equal(figure.about, "Share of periods to be right on. "
    + "1 day ahead: 50% or less (on large), 66% (on small). 28 days ahead: 57% (on large), 77% (on small). "
    + "The dashed line is at 70%.");

  const short = { ...needed, groups: [["1 day", [50]]] };
  assert.match(figureFor({ chart: "needed" }, { published: null, results: { ...RESULTS, charts: { needed: short } } }).why,
    /no needed shares/);
});

test("a chart of tries says the money of each, and what the last row is", () => {
  assert.deepEqual(readChartSpec('{"chart": "tries"}'), { chart: "tries" });
  const tries = {
    of: "best indicator", kinds: ["jumpy", "slow"], note: "Years after: 2022 to 2026",
    groups: [["1 try", [0.135, 0.262]], ["years after", [0.4, 4.81]]],
  };
  const figure = figureFor({ chart: "tries" }, { published: null, results: { ...RESULTS, charts: { tries } } });
  assert.equal(figure.about, "Money at the end for each 1 that holding bitcoin ends with, log scale: "
    + "best indicator. 1 try: 0.14 (jumpy), 0.26 (slow). years after: 0.40 (jumpy), 4.8 (slow). "
    + "Years after: 2022 to 2026. The dashed line is holding.");

  const short = { ...tries, groups: [["1 try", [0.1]]] };
  assert.match(figureFor({ chart: "tries" }, { published: null, results: { ...RESULTS, charts: { tries: short } } }).why,
    /no money by number of tries/);
});

test("a chart of calls says how often a day was large after each of them", () => {
  assert.deepEqual(readChartSpec('{"chart": "calls"}'), { chart: "calls" });
  const calls = { of: "2018 to 2026", kinds: ["after a", "after b"], groups: [["Weekdays", [60.4, 48.9]]] };
  const figure = figureFor({ chart: "calls" }, { published: null, results: { ...RESULTS, charts: { calls } } });
  assert.equal(figure.about, "How often a day moved more than usual, after each call of the rule: "
    + "2018 to 2026. Weekdays: 60% (after a), 49% (after b). The dashed line is half of the days.");

  const short = { ...calls, groups: [["Weekdays", [60]]] };
  assert.match(figureFor({ chart: "calls" }, { published: null, results: { ...RESULTS, charts: { calls: short } } }).why,
    /no share of large days/);
});

test("a chart of weekdays says every day of every measure", () => {
  assert.deepEqual(readChartSpec('{"chart": "weekdays"}'), { chart: "weekdays" });
  const weekdays = { of: "9 weeks", groups: [["Fee", [-6, 5, 12, 16, 21.4, -9, -0.2]]] };
  const draw = (charts) => figureFor({ chart: "weekdays" }, { published: null, results: { ...RESULTS, charts } });
  assert.equal(draw({ weekdays }).about, "Each day against the average of its own week, in percent: "
    + "9 weeks. Fee: Mon \u22126, Tue +5, Wed +12, Thu +16, Fri +21, Sat \u22129, Sun 0.");
  assert.match(draw({ weekdays: { ...weekdays, groups: [["Fee", [1, 2]]] } }).why, /no seven days/);
});

test("a chart of agreement says every length, and which is in use", () => {
  assert.deepEqual(readChartSpec('{"chart": "agreement"}'), { chart: "agreement" });
  const agreement = { of: "a with b", lengths: [7, 21], groups: [["Falls", [0.114, -0.041], 21]] };
  const draw = (one) => figureFor({ chart: "agreement" }, { published: null, results: { ...RESULTS, charts: { agreement: one } } });
  assert.equal(draw(agreement).about, "Agreement of a with b, by how many days back. "
    + "1 is perfect and 0 says nothing. Falls, now 21 days: 7 days 0.11, 21 days \u22120.04.");
  assert.match(draw({ ...agreement, groups: [["Falls", [0.1, 0.2], 20]] }).why, /no agreement/);
  assert.equal(draw({ ...agreement, groups: Array(5).fill(agreement.groups[0]) }).rows, 3);
});

test("a chart of pairs says every bar, and marks the close ones", () => {
  assert.deepEqual(readChartSpec('{"chart": "pairs"}'), { chart: "pairs" });
  const pairs = { of: "3 pairs", edges: [0, 0.5, 0.7, 1], counts: [2, 0, 1], close: 0.7 };
  const draw = (one) => figureFor({ chart: "pairs" }, { published: null, results: { ...RESULTS, charts: { pairs: one } } });
  assert.equal(draw(pairs).about, "How many pairs are how alike: 3 pairs. 0 is nothing in common and "
    + "1 is the same. 0 to 0.5: 2, 0.5 to 0.7: 0, 0.7 to 1: 1.");
  assert.match(draw({ ...pairs, edges: [0, 1] }).why, /no count of pairs/);
});

test("a chart of the next day says which side of the price, and every figure", () => {
  assert.deepEqual(readChartSpec('{"chart": "nextday", "of": "how_far"}'), { chart: "nextday", of: "how_far" });
  assert.throws(() => readChartSpec('{"chart": "nextday"}'), /what about the price, as "of".*how_far, which_way/);
  assert.throws(() => readChartSpec('{"chart": "nextday", "of": "toString"}'), /what about the price/);
  const nextday = { of: "9 days", kinds: ["the same day", "after"], size: 0.1, groups: { how_far: [["Fee", [0.23, -0.041]]] } };
  const draw = (of) => figureFor({ chart: "nextday", of }, { published: null, results: { ...RESULTS, charts: { nextday } } });
  assert.equal(draw("how_far").about, "The chain and how far the price travels: 9 days. 0 is no relation and "
    + "1 is a perfect one. The figures are for the same day; after. Fee: 0.23, \u22120.04. "
    + "The dashed lines, at \u22120.1 and 0.1, are where a relation begins to matter.");
  assert.match(draw("which_way").why, /no figures for the next day/);
});

test("a chart of gains gives each with its range, and where one begins to matter", () => {
  assert.deepEqual(readChartSpec('{"chart": "gains", "of": "which_way"}'), { chart: "gains", of: "which_way" });
  assert.throws(() => readChartSpec('{"chart": "gains"}'), /a gains block says what about the price/);
  const gains = { of: "9 days", size: 0.01, groups: { how_far: [["All", [-0.021, -0.0004, 0.007]], ["Fee", [0.002, 0.011, 0.02]]] } };
  const draw = (of) => figureFor({ chart: "gains", of }, { published: null, results: { ...RESULTS, charts: { gains } } });
  assert.equal(draw("how_far").about, "Predicting how far the price travels the next day: 9 days. By how much the "
    + "error gets smaller when the prediction also knows this, and the range in brackets. Below 0% it gets larger. "
    + "All: 0.0% (\u22122.1% to 0.7%). Fee: 1.1% (0.2% to 2.0%). "
    + "The dashed line, at 1.0%, is where a gain begins to matter.");
  assert.match(draw("which_way").why, /hold no gains/);
});

test("a chart of who feels a force gives each measure in both parts of the days", () => {
  assert.deepEqual(readChartSpec('{"chart": "felt", "of": "market"}'), { chart: "felt", of: "market" });
  assert.throws(() => readChartSpec('{"chart": "felt"}'), /which force, as "of".*market, chain/);
  assert.throws(() => readChartSpec('{"chart": "felt", "of": "toString"}'), /which force/);
  const felt = { kinds: ["before", "after"], size: 0.4, groups: { market: [["Fee", [0.35, -0.131]]] } };
  const draw = (of) => figureFor({ chart: "felt", of }, { published: null, results: { ...RESULTS, charts: { felt } } });
  assert.equal(draw("market").about, "How strongly each measure feels the market's force. 0 is not at all and 1 is "
    + "completely; below 0 the measure falls when the force is strong. The figures are for before; after. "
    + "Fee: 0.35, \u22120.13. The dashed lines, at \u22120.4 and 0.4, are where we say that a measure feels it.");
  assert.match(draw("chain").why, /do not say who feels this force/);
});

test("a chart of the average storm gives the week on each side of the peak", () => {
  assert.deepEqual(readChartSpec('{"chart": "storm"}'), { chart: "storm" });
  assert.throws(() => readChartSpec('{"chart": "storm", "of": "price"}'), /"of" is not something/);
  const values = [40, 1, 2, 3, 4, 5, 6, 7.4, 96, 11, 12, 13, 14, 15, 16, 17, 41];
  const draw = (storm) => figureFor({ chart: "storm" }, { published: null, results: { ...RESULTS, charts: { storm } } });
  assert.equal(draw({ storms: 9, ordinary: 50, values }).about, "The average strength of the days around the peak of "
    + "9 storms, from 8 days before to 8 days after. 100 is the strongest. The seven days before the peak: "
    + "1, 2, 3, 4, 5, 6, 7. The peak: 96. The seven days after: 11, 12, 13, 14, 15, 16, 17. "
    + "The dashed line, at 50, is an ordinary day.");
  assert.match(draw({ storms: 9, ordinary: 50, values: values.slice(1) }).why, /no average storm/);
});

test("a chart of strange moments counts them by year and names those that match", () => {
  assert.deepEqual(readChartSpec('{"chart": "moments"}'), { chart: "moments" });
  assert.throws(() => readChartSpec('{"chart": "moments", "of": "chain"}'), /"of" is not something/);
  const sides = { market: [["2020-01-05", false], ["2022-03-01", true]], chain: [["2022-03-03", true]] };
  const draw = (moments) => figureFor({ chart: "moments" }, { published: null, results: { ...RESULTS, charts: { moments } } });
  assert.equal(draw({ first: "2020-01-01", last: "2022-12-31", near: 3, sides }).about, "The strangest moments of the "
    + "market (2) and of the chain (1), from 2020-01-01 to 2022-12-31. Each line is one moment. The market, by year: "
    + "2020: 1, 2021: 0, 2022: 1. The chain, by year: 2020: 0, 2021: 0, 2022: 1. At most 3 days from a moment of the "
    + "other side: market 2022-03-01; chain 2022-03-03.");
  assert.match(draw({ first: "2020-01-01", last: "2022-12-31", near: 3, sides: { ...sides, chain: [] } }).why, /no strange moments/);
});

test("a chart of the news gives the days of each kind for every number of entries", () => {
  assert.deepEqual(readChartSpec('{"chart": "news"}'), { chart: "news" });
  assert.throws(() => readChartSpec('{"chart": "news", "of": "chain"}'), /"of" is not something/);
  const held = { kinds: ["odd", "even"], days_before: 2, pairs: 9, groups: [["0", [4, 6]], ["1", [5, 3]]] };
  const draw = (news) => figureFor({ chart: "news" }, { published: null, results: { ...RESULTS, charts: { news } } });
  assert.equal(draw(held).about, "How many of the 9 days of each kind had no news that counts in the 2 days before "
    + "them, one entry, two, and so on. The figures are for odd; even. 0: 4, 6. 1: 5, 3.");
  assert.match(draw({ ...held, kinds: ["odd"] }).why, /how much news/);
});
