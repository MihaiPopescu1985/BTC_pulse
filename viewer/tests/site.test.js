import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync } from "node:fs";

import { PAGES, headerOf, sourceOf } from "./helpers/page.js";

/* The three pages are one site, so the header has to be one header. When it
 * was not -- the theme button sat in the dashboard's control row and in the
 * other pages' header -- the dashboard's header was a line of text high and
 * the others were a button high, and everything below jumped down by the
 * difference as a reader moved between them. That is invisible to a test of
 * either page alone, which is why this one compares them. */

test("every page carries the same header", () => {
  const [first, ...rest] = PAGES;
  for (const page of rest) assert.equal(headerOf(page), headerOf(first), page);
});

test("the header names the page you are on, and that page alone", () => {
  for (const page of PAGES) {
    const html = headerOf(page);
    assert.ok(html.includes("Dashboard"), page);
    assert.ok(html.includes("Articles"), page);
    assert.ok(html.includes("Explorer"), page);
  }
});

test("the theme switch is in the header of every page", () => {
  for (const page of PAGES) assert.match(headerOf(page), /<button id="theme"/, page);
});

/* The reading pages fill the page, the way the dashboard does: moving between
 * them should not change how wide the site is. Everything below the header is
 * in one column so the article's type scale has somewhere to live -- it is
 * larger than the dashboard's, because a line this wide needs it. */
/* The dashboard's chart labels are written in index.html and the subtitles
 * beside them at runtime. That is how the bands came to be labelled "Share of
 * main-chain transactions" for a day after they had become counts: the
 * subtitle was updated, because something writes it, and the label was not,
 * because nothing does. Nothing sighted could see the difference either.
 *
 * So a label in the markup cannot be kept in step with the data, and says what
 * is plotted and never how. An empty one is a label the page writes, and the
 * page's own tests check what it writes there. This is every page rather than
 * the dashboard because the next stale label will be on whichever page nobody
 * was thinking about. */
test("no page's markup labels a chart with how it is drawn", () => {
  for (const page of PAGES) {
    const html = sourceOf(page);
    const labels = [...html.matchAll(/aria-label="([^"]*)"/g)].map((found) => found[1]);
    assert.equal(labels.length, (html.match(/aria-label\s*=/g) ?? []).length,
      `${page}: every label in it was read`);
    for (const label of labels) {
      assert.doesNotMatch(label, /logarithmic|linear|scale/i,
        `${page}: "${label}" says how the chart is drawn`);
      assert.doesNotMatch(label, /\bshare\b|percentage|per cent|%/i,
        `${page}: "${label}" says a proportion, and proportions go stale`);
    }
  }
});

test("a reading page holds its content in one column", () => {
  for (const page of ["articles.html", "article.html"]) {
    const html = readFileSync(new URL(`../${page}`, import.meta.url), "utf8");
    const inside = html.slice(html.indexOf("</header>"), html.indexOf("</div>\n  </div>"));
    assert.match(inside, /<div class="column">/, `${page} has no column`);
    for (const tag of ["<h1", '<p class="problem"', "<footer"]) {
      assert.ok(
        inside.indexOf(tag) > inside.indexOf('<div class="column">'),
        `${page}: ${tag} is outside the column`,
      );
    }
  }
});

// A page narrower than the dashboard is what this replaced, and a paragraph
// still measured for a 16px reading column is how it would come back.
test("nothing in the reading column is held to a narrower width", () => {
  const css = readFileSync(new URL("../articles.css", import.meta.url), "utf8");
  const rules = css.replace(/\/\*[\s\S]*?\*\//g, "").split("}");
  const narrowed = rules
    .filter((rule) => /max-width:\s*\d+ch/.test(rule) && !/\.what/.test(rule))
    .map((rule) => rule.trim());
  assert.deepEqual(narrowed, [], "a block in the column is measured narrower than the page");
  assert.match(css, /\.column p \{ max-width: none; \}/, "base.css measures every p at 66ch");
});
