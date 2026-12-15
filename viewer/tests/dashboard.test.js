import { test } from "node:test";
import assert from "node:assert/strict";

import { IDS, idsInPage, mount, sampleData } from "./helpers/page.js";

const DATA = sampleData({ first: "2024-01-01", days: 400 });
const LAST = DATA.last;

test("the stub holds every element the page has, so a missing one is a failure here", () => {
  assert.deepEqual([...IDS].sort(), idsInPage());
});

test("the page draws all three charts and says what it is showing through", async () => {
  const page = await mount({ data: DATA });
  assert.deepEqual(Object.keys(page.charts).sort(), ["amounts", "bands", "price"]);
  assert.equal(page.text("through"), LAST);
  assert.equal(page.elements.problem.hidden, true);
});

test("a link's period reaches every chart, not only the first", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  for (const id of ["price", "amounts", "bands"]) {
    assert.deepEqual(page.window(id), { from: "2024-06-01", to: "2024-07-01" }, id);
  }
});

// The reported bug: with a period selected, changing the scale put the price
// and amounts charts back to all of history and dropped the period from the
// URL, because the rebuilt charts were read for a window they no longer had.
test("changing the scale keeps the period, on every chart and in the URL", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  page.elements.scale.click();
  await page.settled();

  assert.equal(page.text("scale"), "Linear scale");
  for (const id of ["price", "amounts", "bands"]) {
    assert.deepEqual(page.window(id), { from: "2024-06-01", to: "2024-07-01" }, id);
  }
  assert.match(page.url(), /from=2024-06-01/);
  assert.match(page.url(), /to=2024-07-01/);
  assert.match(page.url(), /scale=linear/);
});

test("changing the scale twice is where it started", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  page.elements.scale.click();
  await page.settled();
  page.elements.scale.click();
  await page.settled();

  assert.equal(page.text("scale"), "Log scale");
  assert.deepEqual(page.window("price"), { from: "2024-06-01", to: "2024-07-01" });
  assert.doesNotMatch(page.url(), /scale=/);
});

test("changing the theme keeps the period", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  page.elements.theme.click();
  await page.settled();
  for (const id of ["price", "amounts", "bands"]) {
    assert.deepEqual(page.window(id), { from: "2024-06-01", to: "2024-07-01" }, id);
  }
});

test("a chart switched off and on again comes back on the period, not on all of history", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  page.chartButton("Price").click();
  await page.settled();
  page.chartButton("Price").click();
  await page.settled();

  assert.deepEqual(page.window("price"), { from: "2024-06-01", to: "2024-07-01" });
  assert.equal(page.elements["panel-price"].hidden, false);
});

test("a preset moves every chart and writes itself down", async () => {
  const page = await mount({ data: DATA });
  page.preset("1M").click();
  await page.settled();

  const month = page.window("price");
  assert.equal(month.to, LAST);
  assert.equal(month.from, "2025-01-04");
  assert.deepEqual(page.window("bands"), month);
  assert.equal(page.preset("1M").getAttribute("aria-pressed"), "true");
  assert.match(page.url(), /from=2025-01-04/);
});

test("the whole range is written as no period at all", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  page.preset("All").click();
  await page.settled();
  assert.equal(page.url(), "/viewer/");
});

test("a zoom the reader does is written down once it settles", async () => {
  const page = await mount({ data: DATA });
  page.charts.price.zoomTo("2024-03-01", "2024-04-01");
  await page.settled();
  assert.match(page.url(), /from=2024-03-01&to=2024-04-01/);
});

test("the bands are bucketed to the window, and say so", async () => {
  const wide = await mount({ search: "?from=2024-01-01&to=2024-02-01", data: DATA });
  assert.match(wide.text("bands-sub"), /per UTC day/);
  // The window and a margin either side, times the three bands of the sample.
  const points = Number(wide.text("bands-sub").match(/([\d,]+) points/)[1].replace(/,/g, ""));
  assert.ok(points < DATA.price.length * 3, `${points} points is the whole history again`);
});

test("a link that cannot be read is reported and the page still draws", async () => {
  const page = await mount({ search: "?from=yesterday", data: DATA });
  assert.equal(page.elements.problem.hidden, false);
  assert.match(page.text("problem"), /not fully understood/);
  assert.deepEqual(Object.keys(page.charts).sort(), ["amounts", "bands", "price"]);
});

test("opening a link does not rewrite it", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  await page.settled();
  assert.equal(page.url(), null);
});

// The flag that says "the page moved this, do not write it down" belongs to
// the wait, not to the page: a reader who grabs the zoom inside that wait was
// otherwise never written down.
test("a zoom that lands inside the page's own wait is still written down", async () => {
  const page = await mount({ data: DATA });
  page.preset("1M").click();
  page.charts.price.zoomTo("2024-03-01", "2024-04-01");
  await page.settled();
  assert.match(page.url(), /from=2024-03-01&to=2024-04-01/);
});
