import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

import { ArticleError, checkArticle, facts } from "../article-numbers.js";
import { needsResults } from "../article-charts.js";
import { findBlocks as findMethodBlocks, readMethodSpec, sliceFunction } from "../article-method.js";
import { checkCitations, findCitations, readResults } from "../article-results.js";
import { readPrice, readTxSize } from "../data.js";
import { articleUrl, isSlug, parseArticle, pinLinks, pinnedHref, readIndex } from "../articles.js";

const SHA = "1d757a8206342e15116049ee8c24834ed0a04729";

const article = (header, body = "Some prose.\n") => `---\n${header}\n---\n${body}`;
const HEADER = [
  "title: A title",
  "date: 2026-12-15",
  "status: published",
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
    title: "A title", date: "2026-12-15", status: "published", summary: "One sentence.", data: SHA,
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
  for (const missing of ["title", "date", "status", "summary"]) {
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

// A draft whose analysis has not run has no commit to name. Requiring one
// would be answered with a plausible sha, which is worse than an absence.
test("a draft need not name a dataset commit, and a published article must", () => {
  const without = HEADER.split("\n").filter((line) => !line.startsWith("data:")).join("\n");
  const { meta } = parseArticle(article(without.replace("published", "draft")));
  assert.equal(meta.data, undefined);
  refuses(article(without), /is published and names no "data" commit/);
  // Present but wrong is still refused, draft or not.
  refuses(
    article(`${without.replace("published", "draft")}\ndata: nope`),
    /"nope" is not a commit/,
  );
});

test("an article is a draft or it is published, and nothing else", () => {
  assert.equal(parseArticle(article(HEADER.replace("published", "draft"))).meta.status, "draft");
  refuses(article(HEADER.replace("published", "nearly")), /"nearly" is not draft or published/);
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

// `articles/` is a layer of its own at the root of the repository: one folder
// per article, holding its text and the analysis that produced its figures.
const ROOT = new URL("../../articles/", import.meta.url);
const INDEX = JSON.parse(readFileSync(new URL("index.json", ROOT), "utf8"));
// A folder whose name starts with `_` is not an article -- `_template` is the
// template every article is copied from. Nor is one starting with `.`, which
// belongs to a tool: `pytest articles` leaves a `.pytest_cache` here.
// Everything else is an article and is read as one, so a folder with no
// `article.md` in it fails here rather than being quietly skipped.
const FOLDERS = readdirSync(ROOT, { withFileTypes: true })
  .filter((entry) => entry.isDirectory() && !/^[_.]/.test(entry.name))
  .map((entry) => entry.name)
  .sort();
const ARTICLES = new Map(FOLDERS.map((slug) => [
  slug,
  parseArticle(readFileSync(new URL(`${slug}/article.md`, ROOT), "utf8"), `${slug}/article.md`),
]));
const PUBLISHED = FOLDERS.filter((slug) => ARTICLES.get(slug).meta.status === "published");

test("the index lists exactly the articles whose header says published", () => {
  // Both directions at once: a published article missing from the list is a
  // page nobody can reach, and a draft in the list is an unfinished article
  // presented as a finished one.
  assert.deepEqual(readIndex(INDEX).map((one) => one.slug).sort(), PUBLISHED);
});

test("every article in the repository has a header this page can read", () => {
  // parseArticle already ran on each of them, above: a header it cannot read
  // fails before any test does, which is the point.
  for (const slug of PUBLISHED) {
    const { meta, body } = ARTICLES.get(slug);
    assert.ok(body.trim().length > 0, `${slug} is published with no prose`);
    const listed = readIndex(INDEX).find((one) => one.slug === slug);
    // The list repeats the title and the date, so it can go out of step with
    // the article. This is what stops it.
    assert.equal(listed.title, meta.title, `${slug}: the index disagrees about the title`);
    assert.equal(listed.date, meta.date, `${slug}: the index disagrees about the date`);
  }
});

// 1.6's mechanism, pointed at the real articles rather than a fixture: what
// breaks when the data is corrected is the prose, and this says which
// paragraph to read again.
test("the published datasets still support what every article claims", () => {
  const table = facts({
    price: readPrice(JSON.parse(readFileSync(new URL("../../datasets/daily_price.json", import.meta.url)))),
    txSize: readTxSize(JSON.parse(readFileSync(new URL("../../datasets/daily_tx_size.json", import.meta.url)))),
  });
  for (const [slug, { body }] of ARTICLES) {
    const { claims, failures } = checkArticle(body, table);
    assert.deepEqual(failures, [], `${slug}:\n  ${failures.join("\n  ")}`);
    // A fence that did not parse leaves no claims behind and would pass the
    // line above without checking anything. An article that states nothing is
    // a different matter: its figures come from its own results instead.
    if (body.includes("```claims")) {
      assert.ok(claims.length > 0, `${slug} states nothing its prose leans on`);
    }
  }
});

// Every figure an article cites is a key, not a number, so this cannot catch a
// mistyped digit -- there is none to mistype. What it catches is a key that
// names nothing, which would otherwise be found by the first reader.
test("every figure an article cites is in that article's own results", () => {
  for (const [slug, { meta, body }] of ARTICLES) {
    if (findCitations(body).length === 0 && !needsResults(body)) continue;
    const where = `${slug}/results.json`;
    const results = readResults(
      JSON.parse(readFileSync(new URL(where, ROOT), "utf8")),
      where,
    );
    const { failures } = checkCitations(body, results);
    assert.deepEqual(failures, [], `${slug}:\n  ${failures.join("\n  ")}`);
    // The header names the dataset commit the article was written against and
    // the results name the one the analysis ran at. If they disagree, the
    // prose is describing figures that came from other data than it says.
    assert.equal(results.meta.dataset_commit, meta.data,
      `${slug}: the header and the results disagree about the dataset commit`);
  }
});

// The code an article shows is cut out of the file that ran, so the two cannot
// drift apart -- but a name that no longer matches a function would be found
// by the first reader who opened the fold. This is that reader.
test("every function an article shows is in that article's own analysis", () => {
  for (const [slug, { body }] of ARTICLES) {
    // Read off the Markdown rather than the rendered HTML: the fences are the
    // same blocks, and nothing here renders anything.
    const asked = [...body.matchAll(/```method\n([\s\S]*?)```/g)]
      .map(([, source], index) => readMethodSpec(source, `${slug}: method block ${index + 1}`));
    if (asked.length === 0) continue;
    const source = readFileSync(new URL(`${slug}/analysis.py`, ROOT), "utf8");
    for (const { method } of asked) {
      // Throws with the name if it is not there, which is the assertion.
      const cut = sliceFunction(source, method, `${slug}/analysis.py`);
      assert.ok(cut.code.startsWith(`def ${method}`), `${slug}: ${method} was cut wrong`);
    }
  }
});

// findBlocks works on rendered HTML and the test above works on Markdown. They
// are the same blocks, and this is what says so.
test("a method block reads the same before and after it is rendered", () => {
  const json = '{"method": "shape"}';
  const html = `<pre><code class="language-method">${json.replace(/"/g, "&quot;")}\n</code></pre>`;
  assert.deepEqual(readMethodSpec(findMethodBlocks(html)[0].source), readMethodSpec(json));
});
