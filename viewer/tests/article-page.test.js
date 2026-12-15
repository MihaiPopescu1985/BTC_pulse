import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { mountArticle, sampleData } from "./helpers/page.js";

const SHA = "1d757a8206342e15116049ee8c24834ed0a04729";
const DATA = sampleData({ first: "2024-01-01", days: 400 });

const ARTICLE = `---
title: A worked example
date: 2026-12-15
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

const at = (slug, text = ARTICLE) => ({ [`articles/${slug}.md`]: text });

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
  const source = readFileSync(new URL(`../articles/${slug}.md`, import.meta.url), "utf8");
  const price = JSON.parse(readFileSync(new URL("../../datasets/daily_price.json", import.meta.url)));
  const amounts = JSON.parse(readFileSync(new URL("../../datasets/daily_amounts.json", import.meta.url)));
  const txSize = JSON.parse(readFileSync(new URL("../../datasets/daily_tx_size.json", import.meta.url)));

  const page = await mountArticle({
    search: `?a=${slug}`,
    files: { [`articles/${slug}.md`]: source },
    data: { price, amounts, txSize, first: "2009-01-03", last: "" },
  });
  assert.equal(page.failure, null);
  // Not one citation left unresolved, and none of them a reason in brackets.
  assert.doesNotMatch(page.html(), /`=/);
  assert.doesNotMatch(page.html(), /\[no [a-z]/);
  assert.match(page.html(), /\$4,285/);
});
