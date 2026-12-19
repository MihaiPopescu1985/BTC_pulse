import { test } from "node:test";
import assert from "node:assert/strict";

import { mountExplorer, sampleData } from "./helpers/page.js";

/** The sample, with a price that turns: a straight line has no swings in it. */
function sampleThatTurns(days = 400) {
  const data = sampleData({ days });
  data.price = data.price.map((row, index) => {
    const leg = Math.floor(index / 40);
    const within = index % 40;
    const close = 20000 + leg * 400 + (leg % 2 === 0 ? within : 40 - within) * 260;
    return { ...row, open: close - 20, high: close + 120, low: close - 120, close };
  });
  return data;
}

/* The explorer, mounted. Until this file existed app.js was the one page
 * module in the viewer that nothing mounted: 2,072 lines of which the tests
 * reached the builders underneath and none of the wiring over them. What is
 * tested here is the wiring -- which series a press puts on which chart --
 * because that is where the page's whole purpose lives. */

const names = (chart) => chart.option.series.map((series) => series.name);

test("the page comes up with a selection already drawn", async () => {
  const page = await mountExplorer();
  assert.equal(page.text("problem"), "", "it reported a problem");
  assert.equal(page.panels().length, 1);
  assert.deepEqual(names(page.drawn()[0]), ["close", "sma_5", "sma_10", "sma_20", "sma_30"]);
});

test("a price feature and an on-chain amount go on the same chart", async () => {
  // This is the whole of it. The page held five tables, one per tab, and a tab
  // boundary is a boundary a chart cannot cross: these two were never in the
  // same payload, so no press of anything could have drawn them together.
  const page = await mountExplorer();
  page.choose("close", "daily_amount");
  assert.equal(page.panels().length, 1, "two series, one chart");
  assert.deepEqual(names(page.drawn()[0]), ["close", "daily_amount"]);

  // And on the same days: the amount is read off the row the close is on.
  const [closes, amounts] = page.drawn()[0].option.series.map((series) => series.data);
  assert.equal(closes.length, amounts.length);
});

test("the series are the dataset's, grouped by the file they came out of", async () => {
  const page = await mountExplorer();
  const shown = page.elements.series.children.map((option) => option.textContent);
  assert.ok(shown.some((line) => /^close\b.*price$/.test(line)), shown.slice(0, 3).join(" | "));
  assert.ok(shown.some((line) => /^daily_amount\b.*amounts$/.test(line)));
  // The band names are the dataset's own labels, never a list written here.
  assert.ok(shown.some((line) => line.includes("BTC") && line.endsWith("bands")));
});

test("stacked draws one panel for each series, overlaid draws one for all", async () => {
  const page = await mountExplorer();
  page.choose("close", "daily_amount", "volume");
  assert.equal(page.panels().length, 1);

  page.elements.layout.click();
  // In the table's order, not the order they were clicked: where a series sits
  // is a property of the table, so two readers who picked the same three in a
  // different order are looking at the same page.
  assert.deepEqual(page.panels().map((one) => one.heading), ["close", "volume", "daily_amount"]);
  assert.equal(page.drawn().length, 3, "one chart each");

  page.elements.layout.click();
  assert.equal(page.panels().length, 1);
});

test("every panel says what it is drawing", async () => {
  // The label is what a reader who cannot see the chart is given, and the
  // subtitle is what everyone else reads under it.
  const page = await mountExplorer();
  page.choose("close", "daily_amount");
  const [panel] = page.panels();
  assert.match(panel.label, /close/);
  assert.match(panel.label, /daily_amount/);
  assert.match(panel.sub, /2 series/);
  assert.match(panel.sub, /UTC/);
  // What the axis covers, said apart from what the view opens on, because
  // they are not the same and the axis is the older of the two.
  assert.match(panel.sub, /The axis runs .* to .*; the view opens where the data does\./);
});

test("a filter narrows the list without unpicking what it hides", async () => {
  // A name filtered out is still drawn: the alternative is a reader losing a
  // series to a search they have forgotten they typed.
  const page = await mountExplorer();
  page.choose("close", "daily_amount");
  page.filter("sma");
  // A plain substring of the name, which is why ONCHAIN_TX_SMALL is in here
  // too. Anything cleverer would need a reader to know the rule.
  assert.deepEqual(page.listed(),
    ["sma_5", "sma_10", "sma_20", "sma_30", "ONCHAIN_TX_SMALL"]);
  assert.deepEqual(names(page.drawn()[0]), ["close", "daily_amount"], "still drawn");

  // And picking in the narrowed list leaves them alone: only the names on
  // show are up for change, or a reader would lose a series to a search they
  // have forgotten they typed.
  page.choose("sma_5");
  assert.deepEqual(names(page.drawn()[0]), ["close", "sma_5", "daily_amount"]);

  page.elements["select-visible"].click();
  assert.deepEqual(names(page.drawn()[0]),
    ["close", "sma_5", "sma_10", "sma_20", "sma_30", "daily_amount", "ONCHAIN_TX_SMALL"]);
});

test("picking a selection replaces what was picked, by name and not by position", async () => {
  const page = await mountExplorer();
  page.selection("Amounts");
  assert.deepEqual(names(page.drawn()[0]), ["daily_amount"]);
  page.selection("Value bands");
  // The bands are named by the dataset, so this selection takes the group
  // rather than a list of labels kept here.
  const drawn = names(page.drawn()[0]);
  assert.ok(drawn.length > 0 && drawn.every((name) => name.includes("BTC")), drawn.join(", "));
});

test("the candles are one pick, with the swings riding on them", async () => {
  const page = await mountExplorer({ data: sampleThatTurns() });
  page.selection("Candles");
  const drawn = names(page.drawn()[0]);
  assert.ok(drawn.includes("Candlestick (OHLC)"), drawn.join(", "));
  assert.ok(drawn.some((name) => name.startsWith("Swings")), `no swings among ${drawn.join(", ")}`);

  page.elements.swings.click();
  assert.ok(!names(page.drawn()[0]).some((name) => name.startsWith("Swings")));
});

test("the charts are built with the page's theme, every time they are built", async () => {
  // ECharts cannot read a CSS variable, so a chart holds the colours it was
  // built with. Registering once at startup would leave every chart drawn
  // after a reader pressed the switch in the mode before it.
  const page = await mountExplorer();
  const first = page.themes().length;
  assert.ok(first > 0, "no theme was registered");
  page.choose("close");
  assert.ok(page.themes().length > first, "a redraw reused the old theme");
  assert.equal(page.themes().at(-1).name, "pulse");
});

test("a dataset that cannot be read is said, not drawn as an empty page", async () => {
  const page = await mountExplorer({ without: "daily_amounts.json" });
  assert.match(page.text("problem"), /could not be read/i);
  assert.equal(page.elements.problem.hidden, false);
  assert.equal(page.panels().length, 0);
});

test("the window opens on the days the picked series actually have", async () => {
  // One table of everything means one axis, and it starts at the first
  // on-chain day in 2009. A price series picked on its own would otherwise be
  // shown against eight years of empty plot before it begins.
  // Shaped like the published files, where the chain begins years before
  // there was a price to record.
  const data = sampleData({ days: 400 });
  data.price = data.price.slice(200);
  const page = await mountExplorer({ data });

  page.choose("daily_amount");
  const whole = page.drawn()[0].option.dataZoom[0];
  assert.equal(whole.start, 0, "the amounts run the length of the axis");

  page.choose("close");
  const priceOnly = page.drawn()[0].option.dataZoom[0];
  assert.ok(priceOnly.start > whole.start, `price starts later: ${priceOnly.start}`);
  // Both the wheel and the slider start where the data does, or dragging one
  // would snap the chart to a place the other never showed.
  const [inside, slider] = page.drawn()[0].option.dataZoom;
  assert.equal(inside.start, slider.start);
  assert.equal(inside.end, slider.end);
});

test("stacked charts all open on the same window", async () => {
  // They are zoom-linked, so starting them in different places would have the
  // first drag jump them all somewhere none of them began. These two cover
  // different stretches of the axis, which is when it shows.
  const data = sampleData({ days: 400 });
  data.price = data.price.slice(200);
  const page = await mountExplorer({ data });
  page.choose("close", "daily_amount");
  page.elements.layout.click();
  const windows = page.drawn().map((chart) => chart.option.dataZoom[0].start);
  assert.equal(new Set(windows).size, 1, `two windows: ${windows.join(", ")}`);
});
