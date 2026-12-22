// An article's page, said again in schema.org.
//
// The page says all of this in prose and in its byline already. What is
// checked here is that the second saying makes no claim the first does not --
// and one claim in particular. `written:` is free text because a fixed
// vocabulary for what makes an article would be wrong within a year, and
// schema.org's `author` expects a Person or an Organization. "Claude Opus 5"
// is neither, so it is written as text: a name, with nothing said about what
// kind of thing bears it.

import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync } from "node:fs";

import { slugs } from "../../publish/articles.mjs";
import { LICENSE, block, pageNode } from "../../publish/structured-data.mjs";
import { parseArticle } from "../articles.js";

const repo = (path) => new URL(`../../${path}`, import.meta.url);
const read = (path) => readFileSync(repo(path), "utf8");
const headerOf = (slug) => parseArticle(read(`articles/${slug}/article.md`), slug).meta;

const BLOCKS = /<script type="application\/ld\+json">([\s\S]*?)<\/script>/g;
const blocksIn = (slug) => [...read(`articles/${slug}/index.html`).matchAll(BLOCKS)]
  .map((found) => JSON.parse(found[1]));

const published = () => slugs().filter((slug) => headerOf(slug).status === "published");
const drafts = () => slugs().filter((slug) => headerOf(slug).status !== "published");

const URL_FOR = (slug) =>
  `https://mihaipopescu1985.github.io/BTC_pulse/articles/${slug}/`;

test("every published article states itself, once", () => {
  const found = published();
  assert.ok(found.length > 0, "nothing is published, so this is checking nothing");
  for (const slug of found) {
    const nodes = blocksIn(slug);
    assert.equal(nodes.length, 1, `${slug}: ${nodes.length} blocks`);
    const [node] = nodes;
    assert.equal(node["@type"], "WebPage", slug);
    assert.equal(node["@id"], URL_FOR(slug), slug);
    assert.equal(node.url, URL_FOR(slug), slug);
    assert.ok(!node.url.includes("?"), `${slug}: the address carries a query`);
  }
});

/* The same line the sitemap draws. A draft is listed nowhere and linked from
 * nowhere, and structured data is a publication signal: a draft carrying it
 * would announce itself as the thing its own header says it is not. */
test("and a draft states nothing, though its page is served", () => {
  const found = drafts();
  assert.ok(found.length > 0, "there are no drafts, so this is checking nothing");
  for (const slug of found) {
    assert.deepEqual(blocksIn(slug), [], `${slug} is a draft and states itself`);
  }
});

test("a draft is refused rather than quietly skipped", () => {
  const draft = { ...headerOf(drafts()[0]) };
  assert.throws(() => pageNode(draft, { url: URL_FOR("x") }), /only a published article/);
});

/* The two header lines this markup exists to carry. `reviewedBy` sits on the
 * page and `author` on the article, which is where schema.org puts them: a
 * page is what somebody checked, a work is what somebody wrote. */
test("who wrote it and who accepted it are the lines the header carries", () => {
  for (const slug of published()) {
    const meta = headerOf(slug);
    const [node] = blocksIn(slug);
    assert.equal(node.mainEntity.author, meta.written, slug);
    assert.equal(node.reviewedBy.name, meta.reviewed, slug);
    assert.equal(node.reviewedBy["@type"], "Person", slug);
  }
});

test("the author is a name and not a claim about what bears it", () => {
  for (const slug of published()) {
    const { author } = blocksIn(slug)[0].mainEntity;
    assert.equal(typeof author, "string",
      `${slug}: the author is typed, which says a person or an organization exists`);
  }
});

test("the article's own figures are its title, summary and day", () => {
  const index = JSON.parse(read("articles/index.json"));
  for (const entry of index) {
    const { mainEntity } = blocksIn(entry.slug)[0];
    assert.equal(mainEntity.headline, entry.title, entry.slug);
    assert.equal(mainEntity.description, entry.summary, entry.slug);
    assert.equal(mainEntity.datePublished, entry.date, entry.slug);
    assert.equal(mainEntity.license, LICENSE, entry.slug);
  }
});

/* A published article is frozen, so the only thing that moves is the markup
 * around it. A `dateModified` would report the last time somebody ran the
 * generator, which is the same reason the sitemap states no `lastmod`. */
test("nothing says when it was last modified, because nothing modifies it", () => {
  for (const slug of published()) {
    assert.ok(!("dateModified" in blocksIn(slug)[0].mainEntity), slug);
  }
});

test("a headline that would be cut is refused rather than published cut", () => {
  const meta = { ...headerOf(published()[0]), title: "x".repeat(111) };
  assert.throws(() => pageNode(meta, { url: URL_FOR("x") }), /over 110/);
});

test("a summary cannot end the block it is written into", () => {
  const meta = {
    ...headerOf(published()[0]),
    summary: "A summary. </script><script>alert(1)</script> And more.",
  };
  const written = block(pageNode(meta, { url: URL_FOR("x") }));

  assert.equal((written.match(/<\/script>/g) ?? []).length, 1, "the block ended early");
  assert.ok(!written.includes("<script>alert"));
  const payload = written.slice(written.indexOf("\n") + 1, written.lastIndexOf("</script>"));
  assert.match(JSON.parse(payload).mainEntity.description, /alert\(1\)/);
});

test("an article published without a byline is given no empty one", () => {
  const meta = { ...headerOf(published()[0]) };
  delete meta.written;
  delete meta.reviewed;
  const node = pageNode(meta, { url: URL_FOR("x") });
  assert.ok(!("author" in node.mainEntity));
  assert.ok(!("reviewedBy" in node));
});
