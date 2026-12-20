// The script a generated article page loads.
//
// It is the half that cannot be checked by regenerating the page: the markup
// is held to its sources by published-pages.test.js, and this is what happens
// to that markup once a browser has it.

import { test } from "node:test";
import assert from "node:assert/strict";

import { mountLive } from "./helpers/page.js";

// Shaped as an analysis writes it: a lag, its correlation, and the band
// outside which that correlation means anything.
const RESULTS = {
  meta: { dataset_commit: "1".repeat(40), n: 3406, last_day: "2026-12-13", first_day: "2017-08-17" },
  numbers: {},
  charts: {
    acf_returns: [[1, -0.0444, 0.0336], [2, 0.0436, 0.0337], [3, 0.0019, 0.0337]],
  },
};
const ACF = { id: "figure-1", spec: { chart: "acf", of: "returns" } };

test("each figure the page lists is drawn into its own box", async () => {
  const page = await mountLive({ figures: [ACF], results: RESULTS });
  assert.equal(page.failure, null, String(page.failure));
  assert.equal(page.drawn().length, 1);
  assert.equal(page.drawn()[0].where, "figure-1");
  assert.ok(page.drawn()[0].sets > 0, "an option was set on it");
});

// The results sit beside the page, because the page is in the article's own
// folder. Nothing else may read them, and this is the reading that is allowed.
test("the results are read from beside the page, not from the viewer", async () => {
  const page = await mountLive({ figures: [ACF], results: RESULTS });
  assert.equal(page.asked().length, 1);
  assert.equal(page.asked()[0], "http://127.0.0.1:8000/articles/a-slug/results.json");
});

// An article whose figures were all drawn from the datasets lists none here,
// and a results file nobody asked for is a file nobody should wait on.
test("a page with no figures to draw asks for nothing at all", async () => {
  const page = await mountLive({ figures: [] });
  assert.equal(page.failure, null, String(page.failure));
  assert.deepEqual(page.asked(), []);
  assert.equal(page.drawn().length, 0);
});

// The box is written by the generator and the list is written beside it, so
// one naming something the other does not is a generator bug. The rest of the
// article still draws, and the caption of the missing one is still on the page.
test("a figure with no box on the page does not stop the others", async () => {
  const page = await mountLive({
    figures: [{ id: "figure-404", spec: ACF.spec }, ACF],
    boxes: ["figure-1"],
    results: RESULTS,
  });
  assert.equal(page.failure, null, String(page.failure));
  assert.equal(page.drawn().length, 1);
  assert.equal(page.drawn()[0].where, "figure-1");
});

// A spec is checked here rather than trusted, even though this page and the
// article in it came out of the same repository: the check costs nothing, and
// what it buys is being told which figure was wrong instead of watching a
// chart draw nothing.
test("a figure the page cannot make sense of says which figure it was", async () => {
  const page = await mountLive({
    figures: [{ id: "figure-1", spec: { chart: "acf", of: "returns", scale: "linear" } }],
    results: RESULTS,
  });
  assert.match(String(page.failure), /figure-1/);
  assert.match(String(page.failure), /scale/);
});

// A figure drawn from the datasets needs rows the page does not carry. Listing
// one is a generator bug, and the cost of it must be that figure and not the
// article: every other figure draws, and the one that cannot keeps the caption
// that was carrying its claim anyway.
test("a figure with no source on the page costs that figure and no other", async () => {
  const page = await mountLive({
    figures: [{ id: "figure-1", spec: { chart: "bands", scale: "linear" } }, { ...ACF, id: "figure-2" }],
    boxes: ["figure-1", "figure-2"],
    results: RESULTS,
  });
  assert.equal(page.failure, null, String(page.failure));
  assert.equal(page.drawn().length, 1);
  assert.equal(page.drawn()[0].where, "figure-2");
});

test("and a page whose figures all need the datasets asks for no results", async () => {
  const page = await mountLive({
    figures: [{ id: "figure-1", spec: { chart: "price", scale: "log" } }],
    results: RESULTS,
  });
  assert.equal(page.failure, null, String(page.failure));
  assert.deepEqual(page.asked(), []);
});
