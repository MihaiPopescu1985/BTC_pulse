// The committed article pages, held to the files they were generated from.
//
// A document is derived data that is allowed to be committed, and the whole of
// what makes that safe is this file: one writer, and a test that fails the
// moment the page and its sources disagree. Without it `articles/<slug>/
// index.html` would be a copy of an article that could quietly stop being the
// article -- which is the thing the rule against committing derived data
// exists to prevent.

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { pageFor, slugs, sourcesOf } from "../../publish/articles.mjs";
import { headerOf } from "./helpers/page.js";

const committed = (slug) => readFileSync(
  new URL(`../../articles/${slug}/index.html`, import.meta.url), "utf8",
);

for (const slug of slugs()) {
  test(`${slug}: the committed page is what its sources generate`, async () => {
    const built = await pageFor(slug, await sourcesOf(slug));
    const onDisk = committed(slug);
    if (built.html !== onDisk) {
      // Said as an instruction, because that is the whole fix: the page is not
      // edited, it is written again from what it is made of.
      const at = [...built.html].findIndex((char, index) => onDisk[index] !== char);
      assert.fail(`${slug}/index.html differs from its sources at byte ${at}:\n`
        + `  committed: ${JSON.stringify(onDisk.slice(at, at + 70))}\n`
        + `  generated: ${JSON.stringify(built.html.slice(at, at + 70))}\n`
        + "  run: node publish/articles.mjs");
    }
  });
}

test("every article has a page of its own", () => {
  const found = slugs();
  assert.ok(found.length > 0, "there are articles to publish");
  for (const slug of found) {
    assert.match(committed(slug), /<article class="prose" id="prose">/, slug);
  }
});

// A reader who runs nothing is the reader this page exists for, so the claim
// has to be in the markup rather than in anything a script would add.
test("the page states the article without running a line of script", () => {
  for (const slug of slugs()) {
    const html = committed(slug);
    const prose = html.match(/<article class="prose" id="prose">([\s\S]*?)<\/article>/)[1];
    assert.ok(prose.length > 200, `${slug} has prose in its markup`);
    assert.doesNotMatch(prose, /<script/, `${slug} needs no script to say what it says`);
  }
});

// The page that builds an article out of a URL parameter has no business
// here: handed no parameter, it decides it was given no article and writes
// "Not found" over a title that was already correct. A document may be
// enriched by a script; it is never assembled by one.
test("the page is not built again in the reader's browser", () => {
  for (const slug of slugs()) {
    assert.doesNotMatch(committed(slug), /article-page\.js/, slug);
    // The title is in the markup, which is the same claim from the other side.
    assert.match(committed(slug), /<h1 id="title">[^<]+<\/h1>/, slug);
  }
});

// ---- what the page hands the browser ---------------------------------------

const embedded = (slug) => {
  const found = committed(slug).match(
    /<script type="application\/json" id="figures">([\s\S]*?)<\/script>/,
  );
  assert.ok(found, `${slug} says which figures are drawn`);
  return JSON.parse(found[1].replace(/\\u003c/g, "<"));
};

test("every figure the page lists has a box on the page to draw into", () => {
  for (const slug of slugs()) {
    for (const figure of embedded(slug)) {
      assert.match(committed(slug), new RegExp(`id="${figure.id}"`), `${slug}: ${figure.id}`);
    }
  }
});

// The markup carries the claim and the script carries the drawing, so what is
// handed over is a figure's specification and never a word of its own. A
// number reachable only after a script has run is not published.
test("what is handed to the browser is specifications, not sentences", () => {
  for (const slug of slugs()) {
    for (const figure of embedded(slug)) {
      assert.deepEqual(Object.keys(figure).sort(), ["id", "spec"], slug);
      assert.ok(typeof figure.spec.chart === "string", `${slug}: a chart is named`);
    }
  }
});

test("the page that draws nothing still carries the script that works its switch", () => {
  for (const slug of slugs()) {
    assert.match(committed(slug), /article-live\.js/, slug);
  }
});

// What a figure shows is named where a reader can read it, drawn or not: the
// caption is the claim, and the chart is what a browser adds to it.
test("a figure says what it shows in the markup, not only once drawn", () => {
  const html = committed("are-daily-returns-random");
  const captions = [...html.matchAll(/<p class="sub">([^<]+)/g)].map((found) => found[1]);
  assert.ok(captions.length >= 5, `five figures, found ${captions.length}`);
  for (const caption of captions) assert.match(caption, /\(UTC\)/);
});

// One site, and a page in a folder two deep is still that site. The links
// differ only by where they are reached from.
test("the generated page carries the viewer's own header", () => {
  const html = committed("are-daily-returns-random");
  const found = html.match(/<header class="site">[\s\S]*?<\/header>/);
  assert.ok(found, "the page has a site header");
  const here = found[0].replace(/\.\.\/\.\.\/viewer\//g, "").replace(/\s+/g, " ");
  assert.equal(here, headerOf("article.html"));
});
