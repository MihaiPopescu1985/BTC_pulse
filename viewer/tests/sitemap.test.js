// `sitemap.xml`, held to the site it describes.
//
// It is a document like the article pages: generated, committed, and only safe
// because one program writes it and this file fails the moment it stops
// agreeing with its sources. What a wrong sitemap costs is particular, and it
// is why the checks below are about addresses rather than about markup -- a
// `<loc>` that names nothing is a dead link handed to a reader who will not
// look twice, and a sitemap full of near-empty pages is an invitation to judge
// the site by them.

import test from "node:test";
import assert from "node:assert/strict";

import { existsSync, readFileSync } from "node:fs";

import { slugs } from "../../publish/articles.mjs";
import { SITE, entries, render, sitemap } from "../../publish/sitemap.mjs";

const root = (name) => new URL(`../../${name}`, import.meta.url);
const text = (name) => readFileSync(root(name), "utf8");

const committed = text("sitemap.xml");
const locs = [...committed.matchAll(/<loc>([^<]+)<\/loc>/g)].map((found) => found[1]);

/** The file a `<loc>` is served from, as a path in this repository. */
const fileFor = (loc) => {
  const path = loc.slice(SITE.length);
  if (path === "" || path.endsWith("/")) return `${path}index.html`;
  return path;
};

test("the committed sitemap is what the repository generates", () => {
  const built = sitemap();
  if (built !== committed) {
    const at = [...built].findIndex((char, index) => committed[index] !== char);
    assert.fail(`sitemap.xml differs from its sources at byte ${at}:\n`
      + `  committed: ${JSON.stringify(committed.slice(at, at + 70))}\n`
      + `  generated: ${JSON.stringify(built.slice(at, at + 70))}\n`
      + "  run: node publish/sitemap.mjs");
  }
});

test("it is the document an engine will accept", () => {
  assert.match(committed, /^<\?xml version="1\.0" encoding="UTF-8"\?>\n/);
  assert.match(committed, /<urlset xmlns="http:\/\/www\.sitemaps\.org\/schemas\/sitemap\/0\.9">/);
  assert.equal(locs.length, [...committed.matchAll(/<url>/g)].length);
  assert.ok(locs.length > 0, "nothing is listed, so this file is checking nothing");
});

/* A sitemap speaks for its own directory and below. A URL outside it is not
 * one line an engine skips: it can be grounds for discarding the file. */
test("every page it names is a page of this site", () => {
  for (const loc of locs) assert.ok(loc.startsWith(SITE), `${loc} is outside ${SITE}`);
});

test("and a page that is really there", () => {
  for (const loc of locs) {
    assert.ok(existsSync(root(fileFor(loc))), `${loc} names ${fileFor(loc)}, which is not here`);
  }
});

/* The reason the whole phase exists. A crawler that runs nothing sees 18 words
 * at `viewer/article.html` and 2,450 at the folder the article is published in,
 * and 254 on the dashboard -- which reads "Price — Transactions —" with every
 * figure a dash, because a script fills them. So the line this draws sits
 * between the dashboard and the front door's 354: a page is listed when it
 * says what it says on its own, and linked from the front door when it does
 * not. */
test("and a page that says what it says without running a script", () => {
  const words = (name) => {
    const body = text(name)
      .replace(/<(script|style|template)\b[^>]*>[\s\S]*?<\/\1>/gi, " ")
      .replace(/<[^>]+>/g, " ")
      .replace(/&[a-z#0-9]+;/gi, " ");
    return body.split(/\s+/).filter((word) => /[a-z0-9]/i.test(word)).length;
  };
  for (const loc of locs) {
    const found = words(fileFor(loc));
    assert.ok(found > 300, `${loc} is ${found} words to a reader that runs nothing`);
  }
});

/* Three places list the articles and only `articles/index.json` is written by
 * anything. A published article missing here is one the engines are never told
 * about; a draft listed here is one nobody accepted being offered as if
 * somebody had. */
test("it lists exactly the published articles", () => {
  const published = JSON.parse(text("articles/index.json")).map((entry) => entry.slug);
  const listed = locs
    .filter((loc) => loc.includes("/articles/"))
    .map((loc) => loc.slice(`${SITE}articles/`.length).replace(/\/$/, ""));
  assert.deepEqual([...listed].sort(), [...published].sort());
});

test("and no draft, though a draft has a page of its own", () => {
  const published = new Set(JSON.parse(text("articles/index.json")).map((entry) => entry.slug));
  // The generator's own list of what an article folder is, so "draft" here
  // cannot come to mean something different from what gets a page.
  const drafts = slugs().filter((slug) => !published.has(slug));
  assert.ok(drafts.length > 0, "there are no drafts, so this test is checking nothing");
  for (const slug of drafts) {
    assert.ok(existsSync(root(`articles/${slug}/index.html`)),
      `${slug} has no page, so leaving it out of the sitemap proves nothing`);
    assert.ok(!committed.includes(`/articles/${slug}/`), `${slug} is a draft and is listed`);
  }
});

/* Said in two files, for two different things, and they have to agree: the
 * sitemap names the host for pages and the catalogue names it for the data.
 * Moving the site and changing one of them is the failure this catches. */
test("the address it names for pages is the address the catalogue names for data", () => {
  const catalogue = JSON.parse(text("datasets/catalog.json"));
  assert.ok(catalogue.datasets.length > 0);
  for (const entry of catalogue.datasets) {
    assert.equal(entry.urls.live, `${SITE}datasets/${entry.file}`);
  }
});

/* Only the articles carry a date, because an article's day is the only one on
 * this site that is a fact about the page rather than about the last time
 * somebody ran something. `publish/sitemap.mjs` says why at length. */
test("the articles carry the day they were published, and nothing else carries a date", () => {
  const published = new Map(
    JSON.parse(text("articles/index.json")).map((entry) => [entry.slug, entry.date]),
  );
  for (const { loc, lastmod } of entries()) {
    if (!loc.includes("/articles/")) {
      assert.equal(lastmod, undefined, `${loc} states a date it cannot keep`);
      continue;
    }
    const slug = loc.slice(`${SITE}articles/`.length).replace(/\/$/, "");
    assert.equal(lastmod, published.get(slug), `${slug}: not the day it was published`);
  }
});

test("a page from somewhere else is refused rather than written out", () => {
  assert.throws(
    () => render([{ loc: "https://github.com/MihaiPopescu1985/BTC_pulse" }]),
    /is not a page of/,
  );
});

test("and a sitemap with nothing in it is not a sitemap", () => {
  assert.throws(() => render([]), /at least one page/);
});

/* Nothing on this site can put a `&` in a URL today -- a slug is lowercase
 * letters, digits and hyphens, and the rest of the addresses are fixed. It is
 * escaped anyway because the protocol asks for it, and because the first URL
 * with a query string on the end would otherwise make the file unreadable as a
 * whole rather than wrong in one line. */
test("what goes in a loc is escaped", () => {
  const xml = render([{ loc: `${SITE}viewer/index.html?from=a&to=b` }]);
  assert.match(xml, /<loc>[^<]*\?from=a&amp;to=b<\/loc>/);
  assert.doesNotMatch(xml, /&to=/);
});
