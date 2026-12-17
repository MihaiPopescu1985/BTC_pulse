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
    /"histogram" is not a chart.*price, amounts, bands, distribution, acf, volatility/s);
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
  assert.deepEqual(RESULT_CHARTS, ["distribution", "acf", "volatility"]);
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
