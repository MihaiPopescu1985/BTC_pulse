import { test } from "node:test";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

import { IDS, idsInPage, mount, sampleData } from "./helpers/page.js";
import { rangeFor } from "../periods.js";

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

// It used to be written as no period at all. No period now means the default
// period, so the whole range has to say which days it is or a link to it
// reopens as the last thirty.
test("the whole range says which days it is, and a link to it reopens as itself", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  page.preset("All").click();
  await page.settled();
  assert.match(page.url(), new RegExp(`from=${DATA.first}&to=${LAST}`));

  const again = await mount({ search: page.url().slice(page.url().indexOf("?")), data: DATA });
  assert.deepEqual(again.window("price"), { from: DATA.first, to: LAST });
});

// Long enough that All and 4Y are different ranges: on four hundred days they
// are the same one, and the button that lights says nothing.
test("and the button that lights for it is All, not the longest preset", async () => {
  const long = sampleData({ first: "2019-01-01", days: 2000 });
  const page = await mount({ search: `?from=${long.first}&to=${long.last}`, data: long });
  assert.equal(page.preset("All").getAttribute("aria-pressed"), "true");
  assert.equal(page.preset("4Y").getAttribute("aria-pressed"), "false");
});

// Nine years of daily data answers a different question from the one a reader
// arrives with. The whole history is one button away.
test("a link that names no period shows the last thirty days", async () => {
  const page = await mount({ data: DATA });
  assert.deepEqual(page.window("price"), rangeFor("1M", { first: DATA.first, last: LAST }));
  assert.equal(page.preset("1M").getAttribute("aria-pressed"), "true");
  for (const id of ["amounts", "bands"]) {
    assert.deepEqual(page.window(id), page.window("price"), id);
  }
});

// Written back, it would be pinned to the day it was opened, and a bookmark
// would show a thirty-day window receding into the past.
test("the default period is not written into the link", async () => {
  const page = await mount({ data: DATA });
  assert.equal(page.url(), null, "nothing was written at all");
});

test("a link that does name a period is left alone", async () => {
  const page = await mount({ search: "?from=2024-06-01&to=2024-07-01", data: DATA });
  assert.deepEqual(page.window("price"), { from: "2024-06-01", to: "2024-07-01" });
  const open = await mount({ search: "?from=2024-06-01", data: DATA });
  assert.deepEqual(open.window("price"), { from: "2024-06-01", to: LAST },
    "one end named is still a period, not the default");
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

// The search describes a day by the shape of its candle, so the chart a
// reader checks a match against shows that shape rather than the close alone.
test("the price is drawn as candles, on the scale the reader picked", async () => {
  const page = await mount({ data: DATA });
  assert.equal(page.charts.price.option.series[0].type, "candlestick");
  const [first] = page.charts.price.option.series[0].data;
  const row = DATA.price[0];
  assert.deepEqual(first.slice(1), [row.open, row.close, row.low, row.high],
    "open, close, low, high, in the order ECharts reads them");

  assert.match(page.text("price-sub"), /open, high, low and close/);
  assert.match(page.text("price-sub"), /log scale/);
  page.elements.scale.click();
  await page.settled();
  assert.match(page.text("price-sub"), /linear scale/, "and says so when it changes");
  assert.equal(page.charts.price.option.series[0].type, "candlestick");
});

// A chart read off a log axis and the same chart read off a linear one are
// not the same picture, and by the time a reader is at the third panel the
// button that decided it is well up the page.
test("every chart's subtitle says which scale it is on, and follows the button", async () => {
  const page = await mount({ data: DATA });
  const subs = ["price-sub", "amounts-sub", "bands-sub"];
  for (const id of subs) assert.match(page.text(id), /log scale/, id);

  page.elements.scale.click();
  await page.settled();
  for (const id of subs) {
    assert.match(page.text(id), /linear scale/, id);
    assert.doesNotMatch(page.text(id), /log scale/, id);
  }
});

// The bands became counts and their label went on saying share, which the
// subtitle beside it had already stopped saying. One description of a chart,
// not two that can come to disagree: the label says what is plotted, the
// subtitle says how it is drawn.
test("a plot's own label says what is plotted, and never how", () => {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const labels = [...html.matchAll(/id="plot-[a-z]+"[^>]*aria-label="([^"]+)"/g)]
    .map((found) => found[1]);
  assert.equal(labels.length, 3, "one for each chart");
  for (const label of labels) {
    assert.doesNotMatch(label, /logarithmic|linear|scale/i, label);
    assert.doesNotMatch(label, /share/i, `${label} -- the bands are counts`);
  }
  assert.ok(labels.some((label) => /eight value bands/.test(label)));
});

// ---- which earlier weeks looked like this one ------------------------------

test("the panel ranks earlier windows, and says what it ranked them against", async () => {
  const page = await mount({ data: DATA });
  const said = page.text("similar-sub");
  assert.match(said, /5-day windows ending before /, "what was ranked");
  assert.match(said, /median distance of \d/, "the scale they were ranked on");
  assert.equal(page.matches().length, 10, "the nearest ten, not all of them");
  assert.match(said, /The 10 nearest are listed\./);
  assert.equal(page.elements["similar-day"].value, LAST,
    "the input shows which days the most recent window turned out to be");
});

test("every window the panel lists had already finished", async () => {
  const page = await mount({ data: DATA });
  const query = page.elements["similar-day"].value;
  for (const match of page.matches()) {
    const [, ended] = match.window.split(" to ");
    assert.ok(ended < query, `${match.window} is not earlier than ${query}`);
  }
});

test("a match links to itself with a month either side, and following it stays put", async () => {
  const page = await mount({ data: DATA });
  const [match] = page.matches();
  const [from, to] = match.window.split(" to ");

  const link = new URLSearchParams(match.href.split("?")[1]);
  assert.ok(link.get("from") < from, "a month before it");
  assert.ok(link.get("to") > to, "and a month after, so it is not alone on the chart");

  assert.equal(match.show(), true, "the click is caught rather than reloading the page");
  for (const id of ["price", "amounts", "bands"]) {
    assert.deepEqual(page.window(id), { from: link.get("from"), to: link.get("to") }, id);
  }
});

test("a chosen day is the window's last, and travels in the link", async () => {
  const page = await mount({ data: DATA });
  page.elements["similar-day"].enter("2024-12-01");
  assert.match(page.text("similar-sub"), /windows ending before 2024-11-27/,
    "five days up to and including the first of December");
  assert.match(page.url(), /q=2024-12-01/);
});

test("a chosen length is searched, and travels in the link", async () => {
  const page = await mount({ data: DATA });
  page.elements["similar-length"].enter("20");
  assert.match(page.text("similar-sub"), /20-day windows/);
  assert.match(page.url(), /qlen=20/);
});

test("Latest goes back to the most recent window and leaves no trace", async () => {
  const page = await mount({ search: "?q=2024-12-01", data: DATA });
  assert.match(page.text("similar-sub"), /ending before 2024-11-27/);
  page.elements["similar-latest"].click();
  assert.equal(page.elements["similar-day"].value, LAST);
  assert.doesNotMatch(page.url() ?? "", /q=/, "the default window names itself in no link");
});

// The query window is not the period, so nothing the period does may disturb
// it -- and every link the page writes has to carry it, not just the one
// written when it changed.
test("the query window survives a change of scale and a change of charts", async () => {
  const page = await mount({ search: "?q=2024-12-01&qlen=10", data: DATA });
  page.elements.scale.click();
  await page.settled();
  assert.match(page.url(), /q=2024-12-01/);
  assert.match(page.url(), /qlen=10/);

  page.chartButton("Bands").click();
  assert.match(page.url(), /q=2024-12-01/);
  assert.match(page.url(), /qlen=10/);
  assert.match(page.text("similar-sub"), /10-day windows/, "and the panel is undisturbed");
});

test("a window with too little history behind it is refused, and says how little", async () => {
  const page = await mount({ search: `?q=${DATA.price[100].timestamp}`, data: DATA });
  assert.match(page.text("similar-sub"), /Only \d+ days come before /);
  assert.match(page.text("similar-sub"), /at least 300/);
  assert.equal(page.matches().length, 0, "and nothing is listed");
});

test("the copied link carries the query window as well as the period", async () => {
  const page = await mount({ search: "?q=2024-12-01&qlen=3", data: DATA });
  page.elements.copy.click();
  await page.settled();
  assert.match(page.copied[0], /q=2024-12-01/);
  assert.match(page.copied[0], /qlen=3/);
});
