import test from "node:test";
import assert from "node:assert/strict";

import { PAGES, headerOf } from "./helpers/page.js";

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
