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

Bitcoin closed at \`=close(2024-01-02)\` that day.

[The bands](index.html?charts=bands&from=2024-01-01) show it, and so does
[the protocol](https://bitcoin.org).

\`\`\`claims
close(2024-01-02) > 1000
\`\`\`
`;

const at = (slug, text = ARTICLE) => ({ [`../articles/${slug}/article.md`]: text });

test("the article is rendered, with its figures computed from the data", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.equal(page.failure, null);
  assert.equal(page.text("title"), "A worked example");
  assert.equal(page.title(), "A worked example — BTC Pulse");
  // The sample's close on its second day, formatted, not the call.
  assert.match(page.html(), /closed at \$20,010 that day/);
  assert.doesNotMatch(page.html(), /=close/);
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
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.match(page.text("footnote"), new RegExp(DATA.last));
});

// --- figures the article computed offline ------------------------------------

const RESULTS = JSON.stringify({
  meta: { dataset_commit: SHA, first_day: "2017-08-17", last_day: "2026-12-13", n: 3406 },
  numbers: { excess_kurtosis: 15.751135493199005, worst_day: "2020-03-12" },
  charts: {},
});

const WITH_RESULTS = ARTICLE.replace(
  "Bitcoin closed at \`=close(2024-01-02)\` that day.",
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
// other is being computed while the page is open.
test("the footer separates what was measured offline from what is computed now", async () => {
  const page = await mountArticle({
    search: "?a=worked", files: withResults("worked"), data: DATA,
  });
  assert.match(page.text("footnote"), /computed offline from the datasets as they stood at commit 1d757a8/);
  assert.match(page.text("footnote"), /over 3,406 days ending 2026-12-13/);
  assert.match(page.text("footnote"), new RegExp(`read the published datasets, which end on ${DATA.last}`));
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

// Visible in the prose rather than silently plausible: 1.4's rule.
test("a citation the data cannot answer appears in the text as a reason", async () => {
  const text = ARTICLE.replace("=close(2024-01-02)", "=close(1999-01-01)")
    .replace("close(2024-01-02) > 1000", "close(2024-01-02) > 1000");
  const page = await mountArticle({ search: "?a=odd", files: at("odd", text), data: DATA });
  assert.match(page.html(), /\[no price for 1999-01-01\]/);
});

test("the video is not there unless the article names one", async () => {
  const page = await mountArticle({ search: "?a=worked", files: at("worked"), data: DATA });
  assert.equal(page.elements.video.hidden, true);
});

// 1.7: the page contacts nobody the reader did not ask it to contact.
test("an article with a video shows a button, and nothing is fetched until it is pressed", async () => {
  const text = ARTICLE.replace("---\n\nBitcoin", "video: dQw4w9WgXcQ\n---\n\nBitcoin");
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
  // Not one citation left unresolved, and none of them a reason in brackets.
  assert.doesNotMatch(page.html(), /`=/);
  assert.doesNotMatch(page.html(), /\[no [a-z]/);
  assert.match(page.html(), /\$4,285/);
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
  assert.match(page.html(), /<div class="plot" id="figure-1"><\/div>/);
  assert.match(page.html(), /<figure class="figure stacked"><div class="plot" id="figure-2">/);
  assert.deepEqual(page.figures().map((chart) => chart.where), ["figure-1", "figure-2"]);
});

test("a figure says what it measures, over which days, on which scale", async () => {
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: DATA });
  assert.match(page.html(), /Daily close in US dollars, 2024-01-10 to 2024-02-10 \(UTC\), linear scale\./);
  assert.match(page.html(), /Share of main-chain transactions per UTC \w+, by output value/);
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

test("the stack holds the window bucketed, not every day of it", async () => {
  // Nearly four years, which is past the point where a day apiece is more
  // than the chart can carry: spike 1.3 measured the all-days stack at 193 ms
  // a frame, and the article has no zoom with which to escape it.
  const long = sampleData({ first: "2021-01-01", days: 1400 });
  const page = await mountArticle({ search: "?a=charted", files: withChart(), data: long });
  const bands = page.figures()[1];
  const points = bands.option.series.reduce((sum, series) => sum + series.data.length, 0);
  assert.ok(points < 1400, `${points} points for ${long.price.length} days of three bands`);
  // And it says which period a bucket is, so a reader is not told a week is a
  // day. The count is the one the dashboard's subtitle gives.
  assert.match(page.html(), /per UTC week, by output value, 2021-01-01 to [\d-]+\. [\d,]+ points\./);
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
