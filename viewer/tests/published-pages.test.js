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

import { readChartSpec } from "../article-charts.js";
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
      // A box to draw in, what to draw, and -- where the page carries it --
      // the data to draw. Nothing that reads as a sentence.
      for (const key of Object.keys(figure)) {
        assert.ok(["id", "spec", "series"].includes(key), `${slug}: ${key} is handed over too`);
      }
      assert.ok(typeof figure.spec.chart === "string", `${slug}: a chart is named`);
      const carried = JSON.stringify(figure);
      assert.doesNotMatch(carried, /[a-z]{3,} [a-z]{3,} [a-z]{3,} [a-z]{3,}/,
        `${slug}: ${figure.id} carries what reads as prose`);
    }
  }
});

// Written out and read back is a round trip, and a value may not survive it:
// a window nobody asked for is `from: null` in the page's own hands and means
// the same as not saying it, but read again it is a `from` that is not a day,
// and the page refuses the figure and draws none of the article's others.
test("every specification the page carries can be read back", () => {
  for (const slug of slugs()) {
    for (const figure of embedded(slug)) {
      assert.doesNotThrow(
        () => readChartSpec(JSON.stringify(figure.spec), figure.id),
        `${slug}: ${figure.id} carries ${JSON.stringify(figure.spec)}`,
      );
    }
  }
});

// A chart of the datasets reduces far more than it shows. The page carries
// what is shown, so the evidence under a caption is in the page holding it.
test("a chart of the datasets carries the data it draws", () => {
  const [figure] = embedded("how-to-check-a-number");
  assert.ok(figure.series, "the figure carries its own series");
  assert.equal(figure.series.chart, "bands");
  assert.ok(figure.series.buckets.length > 0, "and the buckets it draws");
  assert.equal(figure.series.labels.length, 8);
  // Reduced, not copied: the rows behind this are two orders of magnitude more.
  assert.ok(JSON.stringify(figure.series).length < 64 * 1024,
    `the series is ${JSON.stringify(figure.series).length} bytes`);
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
