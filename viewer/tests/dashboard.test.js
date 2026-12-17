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

// The bands were shares of a whole on a fixed 0-100% axis, where a band worth
// a hundredth of a percent of a month sat on the baseline and could not be
// read at all. They are counts now, and counts over this range need the log
// axis the other two charts already had.
test("the bands are counts on the scale the reader picked", async () => {
  const page = await mount({ data: DATA });
  const bands = page.charts.bands;
  assert.equal(bands.option.yAxis.type, "log");
  assert.equal(bands.option.yAxis.max, undefined, "a count has no ceiling to pin");
  page.elements.scale.click();
  await page.settled();
  assert.equal(page.charts.bands.option.yAxis.type, "value");
});

// Stacking answers what share each band is of the whole. That is not the
// question: for the same volume there is not enough bitcoin for the 1000+ band
// to ever rival the smallest one, and stacking renders a small band as a
// thickness, which is invisible however the axis is scaled.
test("the bands are not stacked, so each one is read on its own", async () => {
  const page = await mount({ data: DATA });
  for (const series of page.charts.bands.option.series) {
    assert.equal(series.stack, undefined, `${series.name} is stacked`);
    assert.equal(series.areaStyle, undefined, `${series.name} is filled`);
  }
});

test("the bands say which period a count is of, and which scale", async () => {
  const page = await mount({ data: DATA });
  assert.match(page.text("bands-sub"), /Main-chain transactions per UTC \w+, in eight bands/);
  assert.match(page.text("bands-sub"), /log scale/);
  page.elements.scale.click();
  await page.settled();
  assert.match(page.text("bands-sub"), /linear scale/);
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

const SHA = "f".repeat(40);

test("a copied link is pinned to the data it was copied from", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  await page.elements.copy.listeners.click();
  assert.equal(page.copied.length, 1);
  assert.equal(
    page.copied[0],
    `http://127.0.0.1:8000/viewer/?from=2024-06-01&to=2024-07-01&data=${SHA}`,
  );
  assert.equal(page.text("copy"), "Copied");
});

test("copying does not pin the page the reader is on", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  await page.elements.copy.listeners.click();
  assert.equal(page.url(), null);
  assert.equal(page.elements.pinned.hidden, true);
});

test("a page that is already pinned copies that commit without asking again", async () => {
  // commits: null would refuse; the link is pinned all the same, from the URL.
  const page = await mount({ search: `?data=${"a".repeat(40)}`, data: DATA, commits: null });
  await page.elements.copy.listeners.click();
  assert.match(page.copied[0], new RegExp(`data=${"a".repeat(40)}$`));
  assert.equal(page.text("copy"), "Copied");
});

test("the commit is asked for once, however often the link is copied", async () => {
  const page = await mount({ data: DATA });
  await page.elements.copy.listeners.click();
  await page.elements.copy.listeners.click();
  assert.equal(page.asked().filter((url) => url.includes("api.github.com")).length, 1);
  assert.equal(page.copied.length, 2);
  assert.equal(page.copied[0], page.copied[1]);
});

// Being refused is the common case at the edges: offline, or sixty questions
// already asked from this address this hour. The link still carries the
// period, so it is still worth having -- but it must not look pinned.
test("a link that could not be pinned is handed over saying so", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA, commits: null });
  await page.elements.copy.listeners.click();
  assert.equal(page.copied[0], "http://127.0.0.1:8000/viewer/?from=2024-06-01&to=2024-07-01");
  assert.equal(page.text("copy"), "Copied, not pinned");
});

test("a refused clipboard says that instead, and does not claim a copy", async () => {
  const page = await mount({ data: DATA, clipboard: false });
  await page.elements.copy.listeners.click();
  assert.equal(page.copied.length, 0);
  assert.equal(page.text("copy"), "Copy failed");
});

test("the copied link carries the period as it stands, not as the page opened", async () => {
  const page = await mount({ data: DATA });
  page.preset("1M").click();
  await page.settled();
  await page.elements.copy.listeners.click();
  assert.match(page.copied[0], /from=2025-01-04/);
  assert.match(page.copied[0], new RegExp(`data=${SHA}`));
});
