import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { mountArticle, sampleData } from "./helpers/page.js";

const SHA = "1d757a8206342e15116049ee8c24834ed0a04729";
const DATA = sampleData({ first: "2024-01-01", days: 400 });

const ARTICLE = `---
title: A worked example
date: 2026-12-15
status: published
summary: One sentence about it.
data: ${SHA}
---

One paragraph of prose, which is all most of an article is.

[The bands](index.html?charts=bands&from=2024-01-01) show it, and so does
[the protocol](https://bitcoin.org).
`;

const at = (slug, text = ARTICLE) => ({ [`../articles/${slug}/article.md`]: text });

test("the article is rendered, with its header read out of the file", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.equal(page.failure, null);
  assert.equal(page.text("title"), "A worked example");
  assert.equal(page.title(), "A worked example — BTC Pulse");
  assert.match(page.html(), /<p>One paragraph of prose/);
});

test("the byline says when, and against which data, with a way to see it", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.match(page.text("byline"), /15 December 2026/);
  assert.match(page.text("byline"), /1d757a8/);
  assert.deepEqual(page.links("byline"), [`index.html?data=${SHA}`]);
});

// An article with no analysis behind it yet has no commit to name, and the
// byline says that rather than pointing at the charts as they are now.
test("an article pinned to no commit says so, and offers no link to then", async () => {
  const loose = ARTICLE
    .replace("status: published", "status: draft")
    .replace(`data: ${SHA}\n`, "");
  const page = await mountArticle({ search: "?a=worked", files: at("worked", loose), data: DATA });
  assert.equal(page.failure, null);
  assert.match(page.text("byline"), /Pinned to no dataset commit/);
  assert.deepEqual(page.links("byline"), []);
  // The article's own links are left alone when there is no commit to add.
  assert.match(page.html(), /href="index.html\?charts=bands&amp;from=2024-01-01"/);
});

// A draft is kept out of the list, not out of the repository, so its URL works
// and can be shared by anyone who has it.
test("a draft says so where the reader cannot miss it", async () => {
  const draft = ARTICLE.replace("status: published", "status: draft");
  const page = await mountArticle({ search: "?a=worked", files: at("worked", draft), data: DATA });
  assert.equal(page.failure, null);
  assert.match(page.text("byline"), /^Draft\. 15 December 2026/);

  const published = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.doesNotMatch(published.text("byline"), /Draft/);
});

// The article's own links carry the commit, so a reader sees the charts the
// author saw rather than the charts as they are now.
test("links into the dashboard are pinned, and links elsewhere are not", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.match(page.html(), new RegExp(`href="index.html\\?charts=bands&amp;from=2024-01-01&amp;data=${SHA}"`));
  assert.match(page.html(), /href="https:\/\/bitcoin.org"/);
});

test("the footer says which day the figures reach", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  assert.match(page.text("footnote"), new RegExp(DATA.last));
});

// --- figures the article computed offline ------------------------------------

const RESULTS = JSON.stringify({
  meta: { dataset_commit: SHA, first_day: "2017-08-17", last_day: "2026-12-13", n: 3406 },
  numbers: { excess_kurtosis: 15.751135493199005, worst_day: "2020-03-12" },
  charts: {},
});

const WITH_RESULTS = ARTICLE.replace(
  "One paragraph of prose, which is all most of an article is.",
  "An excess kurtosis of \`#numbers.excess_kurtosis 2\`, worst on \`#numbers.worst_day date\`.",
);

const withResults = (slug, text = WITH_RESULTS, results = RESULTS) => ({
  [`../articles/${slug}/article.md`]: text,
  [`../articles/${slug}/results.json`]: results,
});

test("a cited figure is read out of the article's own results", async () => {
  const page = await mountArticle({
    search: "?a=worked", files: withResults("worked"), data: DATA,
  });
  assert.equal(page.failure, null);
  assert.match(page.html(), /excess kurtosis of 15.75, worst on 12 March 2020/);
  assert.doesNotMatch(page.html(), /#numbers/);
  assert.ok(page.asked().includes("../articles/worked/results.json"));
});

// Most articles have no results to cite, and an older one has no results file
// at all. Asking for it anyway would 404 on every one of them.
test("results are fetched only by an article that cites them", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.equal(page.failure, null);
  assert.deepEqual(page.asked().filter((path) => path.endsWith("results.json")), []);
});

// The two provenances are different claims: one figure was measured once, the
// other is being computed while the page is open. The footer names each only
// where it is true.
test("the footer says what was measured offline, and does not claim more", async () => {
  const page = await mountArticle({
    search: "?a=worked", files: withResults("worked"), data: DATA,
  });
  assert.match(page.text("footnote"), /computed offline from the datasets as they stood at commit 1d757a8/);
  assert.match(page.text("footnote"), /over 3,406 days ending 2026-12-13/);
  // This article computes nothing and draws nothing from the datasets, so the
  // footer does not tell a reader its figures come from data that still moves.
  assert.doesNotMatch(page.text("footnote"), /read the published datasets/);
});

// An article may lean on both, and then the footer says both.
test("the footer names the datasets when the page really does read them", async () => {
  const mixed = `${WITH_RESULTS}\n\`\`\`chart\n`
    + '{ "chart": "bands", "from": "2024-01-10", "to": "2024-02-10" }\n```\n';
  const page = await mountArticle({
    search: "?a=worked", files: withResults("worked", mixed), data: DATA,
  });
  assert.equal(page.failure, null);
  assert.equal(page.figures().length, 1);
  assert.match(page.text("footnote"), /computed offline from the datasets as they stood/);
  assert.match(page.text("footnote"), new RegExp(`read the published datasets, which end on ${DATA.last}`));
});

// Nearly two megabytes, on an article whose figures were all measured offline
// and whose charts are drawn from those figures.
test("an article that reads nothing live does not fetch the datasets at all", async () => {
  const page = await mountArticle({
    search: "?a=worked", files: withResults("worked"), data: DATA,
  });
  assert.equal(page.failure, null);
  assert.deepEqual(page.asked().filter((path) => path.includes("datasets/")), []);
});

test("and one that draws a chart of the datasets still does", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  assert.equal(page.failure, null);
  assert.equal(page.asked().filter((path) => path.includes("datasets/")).length, 3);
});

test("a figure the results do not hold is reported in the sentence it was going into", async () => {
  const missing = WITH_RESULTS.replace("#numbers.excess_kurtosis 2", "#numbers.nope 2");
  const page = await mountArticle({
    search: "?a=worked", files: withResults("worked", missing), data: DATA,
  });
  assert.equal(page.failure, null);
  assert.match(page.html(), /the results hold no &quot;numbers.nope&quot;/);
});

// An article's results are part of its shape, so a broken one stops the page
// rather than being read past.
test("results that are not an article's results stop the page", async () => {
  const page = await mountArticle({
    search: "?a=worked",
    files: withResults("worked", WITH_RESULTS, JSON.stringify({ numbers: {} })),
    data: DATA,
  });
  assert.match(String(page.failure), /no "meta" section/);
});

// --- charts drawn from those figures -----------------------------------------

// Six bins, so a reader of this test can count them, and one empty bin so the
// log axis has something to leave out.
const DRAWN = JSON.stringify({
  meta: { dataset_commit: SHA, first_day: "2017-08-17", last_day: "2026-12-13", n: 3406 },
  numbers: { volatility_window_days: 30 },
  charts: {
    distribution: {
      edges: [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3],
      density: [0.1, 0, 4.2, 5.1, 0.8, 0.2],
      normal: [0.01, 0.4, 3.9, 4.0, 0.5, 0.02],
      student_t: [0.09, 0.5, 4.1, 5.0, 0.7, 0.18],
    },
    acf_returns: [[1, -0.0444, 0.0336], [2, 0.0436, 0.0337], [3, 0.0019, 0.0337]],
    acf_absolute_returns: [[1, 0.1823, 0.0336]],
    volatility_30d: [["2017-09-16", 1.1839], ["2017-09-17", 0.5]],
  },
});

const drawing = (block, results = DRAWN) => ({
  "../articles/drawn/article.md": `---
title: A measured example
date: 2026-12-15
status: draft
summary: One sentence about it.
data: ${SHA}
---

Before the figure.

\`\`\`chart
${block}
\`\`\`
`,
  "../articles/drawn/results.json": results,
});

const drawn = async (block, results = DRAWN) => mountArticle({
  search: "?a=drawn", files: drawing(block, results), data: DATA,
});

// The other way of keeping one chart's two descriptions from disagreeing: the
// dashboard's markup says what and its subtitle says how, because the two are
// written in different places; an article writes both from one sentence, so
// the sentence may say how and a screen reader hears everything a reader sees.
test("an article chart's label is the sentence printed under it", async () => {
  const page = await drawn('{"chart": "price", "scale": "linear"}');
  const html = page.html();
  const [, label] = html.match(/class="plot"[^>]*aria-label="([^"]*)"/);
  const [, under] = html.match(/<p class="sub">([\s\S]*?)<\/p>/);
  assert.match(label, /Daily close in USDT/);
  assert.ok(under.startsWith(label), `${under}\ndoes not open with\n${label}`);
  // Only the offer of the same window on the dashboard is the subtitle's own,
  // and it is a link, which is no use read out as part of a label.
  assert.match(under.slice(label.length), /^ <a href="index\.html\?[^"]*">/);
  assert.match(label, /linear scale/, "which this one may say, being written once");
});

// A block naming a result chart is enough on its own: an article may draw its
// results without citing a figure from them in a sentence.
test("a chart drawn from the results fetches them, citation or no citation", async () => {
  const page = await drawn('{"chart": "volatility"}');
  assert.equal(page.failure, null);
  assert.ok(page.asked().includes("../articles/drawn/results.json"));
});

// There is no window to move and no chart on the dashboard showing the same
// thing, so offering a link would point at something else and call it this.
test("a figure measured offline carries no link to the dashboard", async () => {
  const page = await drawn('{"chart": "distribution"}');
  assert.equal(page.failure, null);
  assert.match(page.html(), /<figure class="figure tall"><div class="plot" id="figure-1" role="img"/);
  assert.doesNotMatch(page.html(), /See it on the dashboard/);
  assert.match(page.html(), /Density of daily log returns in 6 bins, over 3406 days to 2026-12-13/);
  assert.match(page.html(), /with a fitted Student-t and a normal over it\. Linear scale\./);
});

test("the histogram holds the measured density with the fitted curves over it", async () => {
  const page = await drawn('{"chart": "distribution"}');
  const [chart] = page.figures();
  assert.deepEqual(chart.option.series.map((one) => one.name),
    ["measured", "Student-t", "normal"]);
  // Bin centres, not edges: a bar belongs in the middle of the bin it counts.
  assert.deepEqual(chart.option.series[0].data[0], [-0.25, 0.1]);
  assert.equal(chart.option.series[0].step, "middle");
  // The curve that fits is solid and the one that does not is dashed, so the
  // picture says which is the claim and which is the reference.
  assert.equal(chart.option.series[1].lineStyle.type, "solid");
  assert.equal(chart.option.series[2].lineStyle.type, "dashed");
  assert.deepEqual(chart.option.legend.data, ["measured", "Student-t", "normal"]);
});

// A log axis cannot show a zero, and a histogram of returns is mostly zeroes
// out in the tails. The gap is where the data has one.
test("a log axis leaves out the bins that hold nothing", async () => {
  const linear = (await drawn('{"chart": "distribution"}')).figures()[0];
  const log = (await drawn('{"chart": "distribution", "scale": "log"}')).figures()[0];
  assert.equal(linear.option.series[0].data.length, 6);
  assert.equal(log.option.series[0].data.length, 5);
  assert.equal(log.option.yAxis.type, "log");
  assert.equal(linear.option.yAxis.type, "value");
});

test("the autocorrelation carries the band a stem is judged against", async () => {
  const page = await drawn('{"chart": "acf", "of": "returns"}');
  const [chart] = page.figures();
  const [stems, upper, lower] = chart.option.series;
  assert.equal(stems.type, "bar");
  assert.deepEqual(stems.data, [[1, -0.0444], [2, 0.0436], [3, 0.0019]]);
  assert.deepEqual(upper.data, [[1, 0.0336], [2, 0.0337], [3, 0.0337]]);
  assert.deepEqual(lower.data, [[1, -0.0336], [2, -0.0337], [3, -0.0337]]);
  // One band, drawn twice: the legend says it once.
  assert.deepEqual(chart.option.legend.data, ["autocorrelation", "95% band"]);
  assert.match(page.html(), /Autocorrelation of daily returns at lags 1 to 3, over 3406 days/);
  assert.match(page.html(), /a stem reaching past them is not explained by chance alone/);
});

test("which series the autocorrelation is of reaches both the chart and the sentence", async () => {
  const page = await drawn('{"chart": "acf", "of": "absolute_returns"}');
  assert.deepEqual(page.figures()[0].option.series[0].data, [[1, 0.1823]]);
  assert.match(page.html(), /Autocorrelation of daily absolute returns at lags 1 to 1/);
});

// The window is the analysis's choice, so the sentence reads it out of the
// results rather than repeating a number this file would have to keep in step.
test("the volatility names the window the analysis chose, as a percentage", async () => {
  const page = await drawn('{"chart": "volatility"}');
  const [chart] = page.figures();
  assert.deepEqual(chart.option.series[0].data.map(([, value]) => value), [118.39, 50]);
  assert.match(page.html(), /Annualised volatility of daily log returns over a 30-day window/);
  assert.match(page.html(), /2017-09-16 to 2017-09-17 \(UTC\), linear scale/);
  // A time series again, so this one is a plain line like the dashboard's.
  assert.equal(chart.option.xAxis.type, "time");
  assert.deepEqual(chart.option.dataZoom, []);
});

test("a series the results do not hold is reported where the chart would be", async () => {
  const empty = JSON.stringify({
    meta: { dataset_commit: SHA, first_day: "a", last_day: "b", n: 1 }, numbers: {}, charts: {},
  });
  for (const [block, reason] of [
    ['{"chart": "distribution"}', /its results hold no distribution/],
    ['{"chart": "acf", "of": "absolute_returns"}', /no autocorrelation of absolute returns/],
    ['{"chart": "volatility"}', /its results hold no volatility series/],
  ]) {
    const page = await drawn(block, empty);
    assert.equal(page.failure, null, `${block} stopped the page`);
    assert.match(page.html(), /This chart could not be drawn/);
    assert.match(page.html(), reason);
    assert.deepEqual(page.figures(), []);
  }
});

// The subtitle has to name the window, and a results file that does not say it
// cannot be described honestly, so the figure says that instead of guessing 30.
test("a volatility series with no window length is not drawn", async () => {
  const noWindow = JSON.parse(DRAWN);
  delete noWindow.numbers.volatility_window_days;
  const page = await drawn('{"chart": "volatility"}', JSON.stringify(noWindow));
  assert.match(page.html(), /do not say how long the volatility window is/);
});

test("a distribution with one edge missing is refused rather than drawn shifted", async () => {
  const bent = JSON.parse(DRAWN);
  bent.charts.distribution.edges = bent.charts.distribution.edges.slice(1);
  const page = await drawn('{"chart": "distribution"}', JSON.stringify(bent));
  assert.match(page.html(), /holds 6 bins and 6 edges, where there is one more edge/);
});

// --- the analysis, where the article shows it --------------------------------

const ANALYSIS = [
  "import numpy",
  "",
  "",
  "def shape(returns):",
  "    return {'sd': returns.std()}",
  "",
].join("\n");

const showing = (block, source = ANALYSIS) => ({
  "../articles/shown/article.md": `---
title: A shown example
date: 2026-12-15
status: draft
summary: One sentence about it.
data: ${SHA}
---

The shape of it, measured like this:

\`\`\`method
${block}
\`\`\`
`,
  "../articles/shown/analysis.py": source,
});

const shown = async (block, source = ANALYSIS) => mountArticle({
  search: "?a=shown", files: showing(block, source), data: DATA,
});

test("an article that shows a function is given the analysis that holds it", async () => {
  const page = await shown('{"method": "shape"}');
  assert.equal(page.failure, null);
  assert.ok(page.asked().includes("../articles/shown/analysis.py"));
  assert.match(page.html(), /<details class="method"><summary>shape\(\), from analysis.py, lines 4 to 5<\/summary>/);
  assert.match(page.html(), /<code class="language-python">def shape\(returns\):/);
});

// Most articles show none of their analysis, and an older one has no
// analysis.py at all. Asking for it anyway would 404 on every one of them.
test("the analysis is fetched only by an article that shows some of it", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.equal(page.failure, null);
  assert.deepEqual(page.asked().filter((path) => path.endsWith("analysis.py")), []);
});

test("a function the analysis does not have is reported where it was going", async () => {
  const page = await shown('{"method": "volatility"}');
  assert.equal(page.failure, null);
  assert.match(page.html(), /This code could not be shown/);
  assert.match(page.html(), /has no function called &quot;volatility&quot;/);
});

test("a link with no article says so instead of showing an empty page", async () => {
  const page = await mountArticle({ search: "", files: at("worked"), data: DATA });
  assert.equal(page.elements.problem.hidden, false);
  assert.match(page.text("problem"), /does not say which article/);
  assert.equal(page.text("title"), "Not found");
});

// The slug becomes a path. It is checked before it is one.
test("a slug that is not a slug is refused without asking for a file", async () => {
  const page = await mountArticle({ search: "?a=../../../etc/passwd", files: at("worked"), data: DATA });
  assert.match(page.text("problem"), /is not an article/);
  assert.deepEqual(page.asked(), []);
});

test("an article that is not there is reported, not drawn blank", async () => {
  const page = await mountArticle({ search: "?a=missing", files: at("worked"), data: DATA });
  assert.notEqual(page.failure, null);
  assert.match(String(page.failure.message), /404/);
});

test("an article with a broken header is reported with what is wrong", async () => {
  const page = await mountArticle({
    search: "?a=broken", files: at("broken", "# No header at all\n"), data: DATA,
  });
  assert.match(String(page.failure.message), /no header/);
});

// 1.7: a thumbnail fetched from i.ytimg.com is Google being contacted on load,
// which is the thing the facade exists to prevent. So the still is ours.
test("the still comes from the article's own folder, not from Google", async () => {
  const text = ARTICLE.replace(
    "---\n\nOne paragraph",
    "video: dQw4w9WgXcQ\nposter: still.webp\n---\n\nOne paragraph",
  );
  const page = await mountArticle({ search: "?a=film", files: at("film", text), data: DATA });
  assert.equal(page.failure, null);
  const frame = page.elements.video.children[0];
  const still = frame.children.find((kid) => kid.className === "poster");
  assert.equal(still.src, "../articles/film/still.webp");
  assert.doesNotMatch(page.asked().join(" "), /ytimg|youtube/);
});

test("an article that names no poster keeps the frame it had", async () => {
  const text = ARTICLE.replace("---\n\nOne paragraph", "video: dQw4w9WgXcQ\n---\n\nOne paragraph");
  const page = await mountArticle({ search: "?a=film", files: at("film", text), data: DATA });
  const frame = page.elements.video.children[0];
  assert.equal(frame.children.find((kid) => kid.className === "poster"), undefined);
  assert.ok(frame.children.some((kid) => kid.textContent === "Play the video"));
});

test("the video is not there unless the article names one", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.equal(page.elements.video.hidden, true);
});

// 1.7: the page contacts nobody the reader did not ask it to contact.
test("an article with a video shows a button, and nothing is fetched until it is pressed", async () => {
  const text = ARTICLE.replace("---\n\nOne paragraph", "video: dQw4w9WgXcQ\n---\n\nOne paragraph");
  const page = await mountArticle({ search: "?a=film", files: at("film", text), data: DATA });
  assert.equal(page.elements.video.hidden, false);
  assert.equal(page.asked().filter((url) => /youtube|google|gstatic/.test(url)).length, 0);

  const frame = page.elements.video.children[0];
  const play = frame.children.find((kid) => kid.textContent === "Play the video");
  assert.ok(play, "no play button");
  assert.match(frame.allText(), /Nothing is requested from YouTube until you press play/);
});

test("the article in the repository renders through the same page", async () => {
  const slug = "how-to-check-a-number";
  const source = readFileSync(new URL(`../../articles/${slug}/article.md`, import.meta.url), "utf8");
  const price = JSON.parse(readFileSync(new URL("../../datasets/daily_price.json", import.meta.url)));
  const amounts = JSON.parse(readFileSync(new URL("../../datasets/daily_amounts.json", import.meta.url)));
  const txSize = JSON.parse(readFileSync(new URL("../../datasets/daily_tx_size.json", import.meta.url)));

  const page = await mountArticle({
    search: `?a=${slug}`,
    files: { [`../articles/${slug}/article.md`]: source },
    data: { price, amounts, txSize, first: "2009-01-03", last: "" },
  });
  assert.equal(page.failure, null);
  // Nothing left half-rendered: no citation still in its backticks, no reason
  // in brackets where a figure should be, no block that could not be drawn.
  assert.doesNotMatch(page.text("prose"), /`[#=]/);
  assert.doesNotMatch(page.html(), /\[no [a-z]|the results hold no/);
  assert.doesNotMatch(page.html(), /could not be (drawn|shown)/);
  assert.ok(page.figures().length > 0, "the article draws nothing");
});

// ---- charts in the text ----------------------------------------------------

const WITH_CHART = `---
title: A chart in a sentence
date: 2026-12-15
status: published
summary: One sentence about it.
data: ${SHA}
---

The price over that winter:

\`\`\`chart
{"chart": "price", "from": "2024-01-10", "to": "2024-02-10", "scale": "linear"}
\`\`\`

And the bands beside it:

\`\`\`chart
{"chart": "bands"}
\`\`\`
`;

const withChart = (text = WITH_CHART) => ({ "../articles/charted/article.md": text });

test("a chart block becomes a figure, drawn where the block was", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  assert.equal(page.failure, null);
  // The JSON is gone from the prose, and a box to draw in is there instead.
  assert.doesNotMatch(page.html(), /language-chart/);
  assert.match(page.html(), /<div class="plot" id="figure-1" role="img" aria-label="Daily close/);
  assert.match(page.html(), /<figure class="figure tall"><div class="plot" id="figure-2"/);
  assert.deepEqual(page.figures().map((chart) => chart.where), ["figure-1", "figure-2"]);
});

test("a figure says what it measures, over which days, on which scale", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  assert.match(page.html(), /Daily close in USDT, 2024-01-10 to 2024-02-10 \(UTC\), linear scale\./);
  assert.match(page.html(), /Main-chain transactions per UTC \w+, in eight bands by output value/);
});

test("a figure links to the same window on the dashboard, pinned to the article", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  const href = page.html().match(/href="(index.html[^"]*)"/)[1].replace(/&amp;/g, "&");
  const url = new URL(href, "https://example.org/viewer/");
  assert.equal(url.searchParams.get("from"), "2024-01-10");
  assert.equal(url.searchParams.get("charts"), "price");
  assert.equal(url.searchParams.get("scale"), "linear");
  assert.equal(url.searchParams.get("data"), SHA);
});

test("the chart is drawn over the window it was given, and no further", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  const [price] = page.figures();
  const day = (ms) => new Date(ms).toISOString().slice(0, 10);
  assert.equal(day(price.option.xAxis.min), "2024-01-10");
  assert.equal(day(price.option.xAxis.max), "2024-02-10");
  // Sliced, not merely bounded: a log axis fed the whole history rescales to
  // it and draws the window as a flat line across the middle.
  const points = price.option.series[0].data;
  assert.equal(day(points[0][0]), "2024-01-10");
  assert.equal(day(points.at(-1)[0]), "2024-02-10");
  assert.equal(points.length, 32);
});

test("a figure in a text does not take hold of the wheel", async () => {
  // An inside zoom over a figure is a page that stops scrolling where the
  // reader did not ask it to. The period is the author's; the link moves it.
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  for (const chart of page.figures()) assert.deepEqual(chart.option.dataZoom, []);
});

test("the bands hold the window bucketed, not every day of it", async () => {
  // Nearly four years, which is past the point where a day apiece is more
  // than the chart can carry: spike 1.3 measured the all-days version at
  // 193 ms a frame, and the article has no zoom with which to escape it.
  const long = sampleData({ first: "2021-01-01", days: 1400 });
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: long });
  const bands = page.figures()[1];
  const points = bands.option.series.reduce((sum, series) => sum + series.data.length, 0);
  assert.ok(points < 1400, `${points} points for ${long.price.length} days of three bands`);
  // And it says which period a bucket is, so a reader is not told a week is a
  // day. The count is the one the dashboard's subtitle gives.
  assert.match(
    page.html(),
    /per UTC week, in eight bands by output value, 2021-01-01 to [\d-]+, log scale\. [\d,]+ points\./,
  );
});

test("a chart block that is wrong says so where the chart would have been", async () => {
  const page = await mountArticle({
    search: "?a=charted",
    files: withChart(WITH_CHART.replace('"chart": "bands"', '"chart": "volume"')),
    data: DATA,
  });
  assert.equal(page.failure, null);
  assert.match(page.html(), /This chart could not be drawn: chart block 2: &quot;volume&quot; is not a chart/);
  // The other figure is unaffected: one bad block is not a broken article.
  assert.equal(page.figures().length, 1);
});

test("a window the datasets cannot cover says that, rather than drawing nothing", async () => {
  const page = await mountArticle({
    search: "?a=charted",
    files: withChart(WITH_CHART.replace('"from": "2024-01-10", "to": "2024-02-10"',
      '"from": "1999-01-01", "to": "1999-12-31"')),
    data: DATA,
  });
  assert.match(page.html(), /This chart could not be drawn: the datasets hold no price between 1999-01-01 and 1999-12-31/);
});

test("an article with no chart in it does not reach for the chart library", async () => {
  // Most articles have none, and a megabyte is a poor way to begin one.
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.equal(page.figures().length, 0);
});

test("a figure follows the theme, because it holds the colours it was drawn with", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  const drawn = page.figures().map((chart) => chart.sets);
  page.elements.theme.click();
  await new Promise((resolve) => { setTimeout(resolve, 150); });
  const after = page.figures().map((chart) => chart.sets);
  assert.ok(after.every((count, index) => count > drawn[index]), `${drawn} -> ${after}`);
});

/* This page and `articles/<slug>/` are the same article at two addresses, and
 * a reader with a browser cannot tell them apart. The folder is the one that
 * holds the working, so it is the one named here -- and named by the script,
 * because the markup serves every article and cannot know which it is about.
 */
test("the page says where the article it assembled really lives", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  const [link] = page.elements.head.children;

  assert.ok(link, "nothing was written into the head");
  assert.equal(link.rel, "canonical");
  assert.equal(link.href, "../articles/worked/");
  assert.ok(!link.href.includes("?"), "a canonical may not carry a query");
});

test("and says nothing when it was handed no article to assemble", async () => {
  const page = await mountArticle({ search: "", files: {}, data: DATA });
  assert.equal(page.text("title"), "Not found");
  assert.deepEqual(page.elements.head.children, [],
    "a page that found no article named one anyway");
});
