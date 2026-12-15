import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

import { ArticleError, checkArticle, facts } from "../article-numbers.js";
import { readPrice, readTxSize } from "../data.js";
import { articleUrl, isSlug, parseArticle, pinLinks, pinnedHref, readIndex } from "../articles.js";

const SHA = "1d757a8206342e15116049ee8c24834ed0a04729";

const article = (header, body = "Some prose.\n") => `---\n${header}\n---\n${body}`;
const HEADER = [
  "title: A title",
  "date: 2026-12-15",
  "summary: One sentence.",
  `data: ${SHA}`,
].join("\n");

const refuses = (text, pattern) => assert.throws(
  () => parseArticle(text, "x.md"),
  (error) => error instanceof ArticleError && pattern.test(error.message),
  `accepted ${JSON.stringify(text)}`,
);

test("the header is read and the prose is what follows it", () => {
  const { meta, body } = parseArticle(article(HEADER, "# Heading\n\nText.\n"));
  assert.deepEqual(meta, {
    title: "A title", date: "2026-12-15", summary: "One sentence.", data: SHA,
  });
  assert.equal(body, "# Heading\n\nText.\n");
});

test("a video is optional and is an id, never a URL", () => {
  const { meta } = parseArticle(article(`${HEADER}\nvideo: dQw4w9WgXcQ`));
  assert.equal(meta.video, "dQw4w9WgXcQ");
  refuses(article(`${HEADER}\nvideo: https://youtu.be/dQw4w9WgXcQ`), /not a video id/);
});

test("an article with no header is refused rather than published untitled", () => {
  refuses("# Just prose\n", /no header/);
  refuses("---\ntitle: A title\n", /no header/);
});

test("every required field is required", () => {
  for (const missing of ["title", "date", "summary", "data"]) {
    const header = HEADER.split("\n").filter((line) => !line.startsWith(`${missing}:`)).join("\n");
    refuses(article(header), new RegExp(`no "${missing}"`));
  }
});

// A misspelt key would otherwise publish an article with no title at all.
test("a key the page does not know is a failure, not something to ignore", () => {
  refuses(article(`${HEADER}\ntilte: oops`), /"tilte" is not a header/);
});

test("a field given twice is a failure, because only one of them is meant", () => {
  refuses(article(`${HEADER}\ntitle: Another`), /given twice/);
});

test("the date is a day and the data is a full commit", () => {
  refuses(article(HEADER.replace("2026-12-15", "15 December")), /not a day/);
  refuses(article(HEADER.replace(SHA, SHA.slice(0, 7))), /not a commit/);
});

test("blank lines and comments in the header are allowed", () => {
  const { meta } = parseArticle(article(`# written by hand\n\n${HEADER}\n`));
  assert.equal(meta.title, "A title");
});

test("the index is checked and ordered newest first", () => {
  const entries = readIndex([
    { slug: "older", title: "B", date: "2026-01-01", summary: "s" },
    { slug: "newest", title: "A", date: "2026-12-15", summary: "s" },
    { slug: "also-newest", title: "C", date: "2026-12-15", summary: "s" },
  ]);
  assert.deepEqual(entries.map((one) => one.slug), ["also-newest", "newest", "older"]);
});

test("an index that is wrong is refused with the entry that is wrong", () => {
  const good = { slug: "a-slug", title: "T", date: "2026-12-15", summary: "s" };
  assert.throws(() => readIndex({}), /must be a list/);
  assert.throws(() => readIndex([{ ...good, slug: "Not A Slug" }]), /is not a slug/);
  assert.throws(() => readIndex([{ ...good, date: "yesterday" }]), /is not a day/);
  assert.throws(() => readIndex([{ ...good, summary: "" }]), /has no "summary"/);
  assert.throws(() => readIndex([good, good]), /listed twice/);
});

// The slug becomes a file name, so this is what stands between the URL and the
// rest of the server.
test("a slug is a slug, and nothing that walks out of the directory is one", () => {
  for (const bad of ["../../etc/passwd", "a/b", "a.md", "Caps", "-leading", "trailing-", "a--b", ""]) {
    assert.equal(isSlug(bad), false, `accepted ${bad}`);
    assert.throws(() => articleUrl(bad), ArticleError);
  }
  assert.equal(articleUrl("are-returns-random"), "article.html?a=are-returns-random");
});

test("a link into the dashboard is pinned to the article's data", () => {
  assert.equal(
    pinnedHref("index.html?from=2017-08-17&to=2026-12-12&charts=bands", SHA),
    `index.html?from=2017-08-17&to=2026-12-12&charts=bands&data=${SHA}`,
  );
  assert.equal(pinnedHref("index.html", SHA), `index.html?data=${SHA}`);
});

test("a link that says its own data, or goes anywhere else, is left alone", () => {
  const pinned = `index.html?data=${"a".repeat(40)}`;
  assert.equal(pinnedHref(pinned, SHA), pinned);
  for (const href of ["explore.html?x=1", "https://example.com/index.html", "../index.html", "#section"]) {
    assert.equal(pinnedHref(href, SHA), href);
  }
});

test("without a commit nothing is pinned, rather than something being invented", () => {
  assert.equal(pinnedHref("index.html?from=2024-01-01", ""), "index.html?from=2024-01-01");
  assert.equal(pinnedHref("index.html", "not-a-commit"), "index.html");
});

test("every link in rendered HTML is pinned in one pass", () => {
  const html = '<p><a href="index.html?charts=bands">a chart</a> and '
    + '<a href="https://bitcoin.org">the protocol</a>.</p>';
  const pinned = pinLinks(html, SHA);
  assert.match(pinned, new RegExp(`href="index.html\\?charts=bands&amp;data=${SHA}"`));
  assert.match(pinned, /href="https:\/\/bitcoin.org"/);
});

// A Markdown renderer writes `a=1&b=2` into HTML as `a=1&amp;b=2`. Read
// without undoing that, the query gains a parameter called `amp;b`.
test("an escaped ampersand in a link survives being pinned", () => {
  const html = '<a href="index.html?charts=bands&amp;from=2024-01-01">x</a>';
  const pinned = pinLinks(html, SHA);
  assert.equal(
    pinned,
    `<a href="index.html?charts=bands&amp;from=2024-01-01&amp;data=${SHA}">x</a>`,
  );
  assert.doesNotMatch(pinned, /amp%3B|amp;from=.*amp;from/);
});

test("a link that is not pinned keeps the bytes it arrived with", () => {
  const html = '<a href="https://example.com/?a=1&amp;b=2">x</a>';
  assert.equal(pinLinks(html, SHA), html);
});

// ---- the articles in the repository ----------------------------------------

const here = (path) => new URL(path, import.meta.url);
const INDEX = JSON.parse(readFileSync(here("../articles/index.json"), "utf8"));
const FILES = readdirSync(here("../articles/")).filter((name) => name.endsWith(".md"));

test("the index lists exactly the articles that exist", () => {
  assert.deepEqual(
    readIndex(INDEX).map((one) => `${one.slug}.md`).sort(),
    [...FILES].sort(),
  );
});

test("every article in the repository has a header this page can read", () => {
  for (const name of FILES) {
    const { meta, body } = parseArticle(readFileSync(here(`../articles/${name}`), "utf8"), name);
    assert.ok(body.trim().length > 0, `${name} has no prose`);
    const listed = readIndex(INDEX).find((one) => `${one.slug}.md` === name);
    // The list repeats the title and the date, so it can go out of step with
    // the article. This is what stops it.
    assert.equal(listed.title, meta.title, `${name}: the index disagrees about the title`);
    assert.equal(listed.date, meta.date, `${name}: the index disagrees about the date`);
  }
});

// 1.6's mechanism, pointed at the real articles rather than a fixture: what
// breaks when the data is corrected is the prose, and this says which
// paragraph to read again.
test("the published datasets still support what every article claims", () => {
  const table = facts({
    price: readPrice(JSON.parse(readFileSync(here("../../datasets/daily_price.json")))),
    txSize: readTxSize(JSON.parse(readFileSync(here("../../datasets/daily_tx_size.json")))),
  });
  for (const name of FILES) {
    const { body } = parseArticle(readFileSync(here(`../articles/${name}`), "utf8"), name);
    const { citations, claims, failures } = checkArticle(body, table);
    assert.deepEqual(failures, [], `${name}:\n  ${failures.join("\n  ")}`);
    assert.ok(citations.length > 0, `${name} cites no figure from the data`);
    assert.ok(claims.length > 0, `${name} states nothing its prose leans on`);
  }
});
