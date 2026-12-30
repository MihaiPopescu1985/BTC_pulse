import { test } from "node:test";
import assert from "node:assert/strict";

import { mountExplorer, sampleData, sourceOf } from "./helpers/page.js";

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
  // A plain substring of the name. Anything cleverer would need a reader to
  // know the rule.
  assert.deepEqual(page.listed(), ["sma_5", "sma_10", "sma_20", "sma_30"]);
  assert.deepEqual(names(page.drawn()[0]), ["close", "daily_amount"], "still drawn");

  // And picking in the narrowed list leaves them alone: only the names on
  // show are up for change, or a reader would lose a series to a search they
  // have forgotten they typed.
  page.choose("sma_5");
  assert.deepEqual(names(page.drawn()[0]), ["close", "sma_5", "daily_amount"]);

  page.elements["select-visible"].click();
  assert.deepEqual(names(page.drawn()[0]),
    ["close", "sma_5", "sma_10", "sma_20", "sma_30", "daily_amount"]);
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
  // There is no button for it, and the link holds the whole view, so a reader
  // left looking at an empty page is told the one thing that gets them out.
  assert.match(page.text("problem"), /refreshing the page tries again/i);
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

/* What the link holds. Three pages can be linked to now, and this one is the
 * hardest of them: what it shows is not three named charts but any of
 * about a hundred series, so the link has to carry names the page works out in
 * the browser from files the URL module never reads. */

const PRICE = ["close", "sma_5", "sma_10", "sma_20", "sma_30"];

test("a bare link is left bare, so it keeps meaning whatever the page opens on", () => mountExplorer()
  .then((page) => {
    assert.deepEqual(page.drawn()[0].option.series.map((one) => one.name), PRICE);
    // Not rewritten into a list of names the reader never chose: a link with
    // no series in it means "the page chooses", and that has to survive being
    // opened.
    assert.equal(page.url(), null);
  }));

test("a link names the series it draws", async () => {
  const page = await mountExplorer({ search: "?series=daily_amount,close" });
  assert.equal(page.panels().length, 1);
  // In the table's order, which is the order they are drawn in, and not the
  // order the link happened to spell them.
  assert.deepEqual(page.drawn()[0].option.series.map((one) => one.name),
    ["close", "daily_amount"]);
  // And the link is put back into that order, so two readers looking at the
  // same chart hold the same link.
  assert.equal(page.url(), "?series=close,daily_amount");
});

test("the candlestick travels under the name of the selection that draws it", async () => {
  // Its label has spaces and brackets in it, and it is not a series in the
  // table at all -- it is four of them drawn as one.
  const page = await mountExplorer({ search: "?series=candles" });
  assert.deepEqual(page.drawn()[0].option.series.map((one) => one.type).slice(0, 1), ["candlestick"]);

  const back = await mountExplorer();
  back.selection("Candles");
  assert.equal(back.url(), "?series=candles");
});

test("a series the table does not hold is dropped, and the reader is told which", async () => {
  const page = await mountExplorer({ search: "?series=close,not_a_series" });
  assert.deepEqual(page.drawn()[0].option.series.map((one) => one.name), ["close"]);
  assert.match(page.text("problem"), /not_a_series/);
  // And the address bar is corrected to what is actually on the screen.
  assert.equal(page.url(), "?series=close");
});

test("picking writes what is drawn into the address bar", async () => {
  const page = await mountExplorer();
  page.choose("daily_amount", "close");
  assert.equal(page.url(), "?series=close,daily_amount");
  page.elements["select-none"].click();
  // Not a bare link: picking nothing is an answer, and a link that dropped it
  // would hand somebody back the price.
  assert.equal(page.url(), "?series=");
});

test("a selection lights up for the set it names, however that set arrived", async () => {
  // A selection is a starting point, not a state: the link holds the series,
  // and the button is worked out from them. So a link that names exactly those
  // five finds the Price button pressed, without the link saying so.
  const page = await mountExplorer({ search: `?series=${PRICE.join(",")}` });
  const pressed = page.elements.selections.children
    .filter((one) => one.getAttribute("aria-pressed") === "true")
    .map((one) => one.textContent);
  assert.deepEqual(pressed, ["Price"]);

  page.choose("close");
  assert.deepEqual(page.elements.selections.children
    .filter((one) => one.getAttribute("aria-pressed") === "true"), []);

  // Exactly its own, not merely all of its own: a reader who starts from Price
  // and adds an amount to it is no longer looking at Price.
  page.choose(...PRICE, "daily_amount");
  assert.deepEqual(page.elements.selections.children
    .filter((one) => one.getAttribute("aria-pressed") === "true"), []);
});

test("the layout and the overlays are in the link, both ways", async () => {
  const page = await mountExplorer({ search: "?series=candles&layout=stacked&swings=off" });
  assert.equal(page.elements.layout.getAttribute("aria-pressed"), "true");
  assert.equal(page.elements.swings.getAttribute("aria-pressed"), "false");
  const drawn = page.drawn()[0].option.series.map((one) => one.name);
  assert.ok(!drawn.some((name) => name.startsWith("Swings")), `swings drawn: ${drawn}`);

  page.elements.swings.click();
  assert.equal(page.url(), "?series=candles&layout=stacked");
  page.elements.pivots.click();
  assert.equal(page.url(), "?series=candles&layout=stacked&pivots=on");
});

test("a zoom writes down the days it landed on, once the reader stops moving it", async () => {
  const page = await mountExplorer({ data: sampleData({ first: "2024-01-01", days: 400 }) });
  page.zoomTo(0, 50);
  // Nothing is written while the drag is still going: the charts already show
  // it, and only the address bar has to catch up.
  assert.equal(page.url(), null);
  await page.settled();
  assert.match(page.url(), /from=2024-01-01&to=2024-0/);
});

test("a link naming a period opens on it, and not on where the data is", async () => {
  const data = sampleData({ first: "2024-01-01", days: 400 });
  const page = await mountExplorer({ search: "?series=close&from=2024-03-01&to=2024-04-01", data });
  const [inside, slider] = page.drawn()[0].option.dataZoom;
  assert.ok(inside.start > 0, `opened at ${inside.start}`);
  assert.deepEqual({ start: inside.start, end: inside.end }, { start: slider.start, end: slider.end });

  // And it is still that period after the picked series change under it.
  page.choose("close", "daily_amount");
  assert.equal(page.drawn()[0].option.dataZoom[0].start, inside.start);
});

test("Copy link hands over a link with the data pinned to it", async () => {
  const page = await mountExplorer();
  page.choose("close");
  const link = await page.copyLink();
  assert.equal(link, `http://127.0.0.1:8000/viewer/explore.html?series=close&data=${"f".repeat(40)}`);
  assert.equal(page.text("copy"), "Copied");
});

test("a link that cannot be pinned is still a link, and says which it is", async () => {
  const page = await mountExplorer({ commits: null });
  const link = await page.copyLink();
  assert.ok(link.startsWith("http://127.0.0.1:8000/viewer/explore.html"), link);
  assert.ok(!link.includes("data="), link);
  assert.equal(page.text("copy"), "Copied, not pinned");
});

test("a page opened from a pinned link says so, and offers the way back out", async () => {
  const page = await mountExplorer({ search: "?data=abcdef1" });
  assert.equal(page.elements.pinned.hidden, false);
  assert.match(page.elements.pinned.allText(), /pinned to the data as it stood at commit abcdef1/);
  // The way out is a link, not an instruction.
  assert.deepEqual(page.elements.pinned.links(), ["/viewer/explore.html"]);
});

test("a panel says which period it is showing, when a link named one", async () => {
  const data = sampleData({ first: "2024-01-01", days: 400 });
  const whole = await mountExplorer({ search: "?series=close", data });
  assert.match(whole.panels()[0].sub, /the view opens where the data does/);

  const period = await mountExplorer({
    search: "?series=close&from=2024-03-01&to=2024-04-01", data,
  });
  assert.match(period.panels()[0].sub, /this view is 2024-03-01 to 2024-04-01/);
});

test("the scale is the reader's preference, and the panel says what became of it", async () => {
  const price = await mountExplorer({ search: "?series=close" });
  assert.match(price.panels()[0].sub, /one value per UTC day, USDT per BTC, log scale\./);

  // The same preference, a series that cannot honour it, and the name of the
  // series that could not. A price that only ever rises has no negative return
  // in it, so this is the sample that turns.
  const signed = await mountExplorer({ search: "?series=r1", data: sampleThatTurns() });
  assert.match(signed.panels()[0].sub, /linear scale, r1 reaching zero or below\./);

  // An amount with a day of none in it is drawn, and the gap is said.
  const data = sampleData();
  data.fees[3].fees = 0;
  const gap = await mountExplorer({ search: "?series=daily_fees", data });
  assert.match(gap.panels()[0].sub, /log scale, with a gap on days at zero for daily_fees\./);
});

test("the scale travels in the link, and the button says which one is on", async () => {
  const page = await mountExplorer({ search: "?series=close&scale=linear" });
  assert.equal(page.elements.scale.textContent, "Linear scale");
  assert.equal(page.elements.scale.getAttribute("aria-pressed"), "false");
  assert.match(page.panels()[0].sub, /linear scale\./);

  page.elements.scale.click();
  assert.equal(page.elements.scale.textContent, "Log scale");
  assert.equal(page.url(), "?series=close");
  assert.match(page.panels()[0].sub, /log scale\./);
});

test("the scale a reader chooses travels in the link they copy", async () => {
  // Log is the default and drops out of a link, so switching back to it says
  // nothing about whether the scale is written at all. Only the other way
  // round asks the question.
  const page = await mountExplorer({ search: "?series=close" });
  assert.equal(page.url(), "?series=close");

  page.elements.scale.click();
  assert.match(page.panels()[0].sub, /linear scale\./);
  assert.equal(page.url(), "?series=close&scale=linear");
  assert.match(await page.copyLink(), /[?&]scale=linear(&|$)/);
});

test("a chart says what its series are in, and says it once per unit", async () => {
  // Five moving averages are one answer to "in what?", and the page draws any
  // series against any other, so a mixed overlay is the ordinary case rather
  // than the exception.
  const one = await mountExplorer({ search: "?series=close,sma_5,sma_10" });
  assert.match(one.panels()[0].sub, /one value per UTC day, USDT per BTC, /);

  const mixed = await mountExplorer({ search: "?series=close,daily_amount" });
  assert.match(mixed.panels()[0].sub, /USDT per BTC and BTC, /);
});

test("a z-score beside a price gets its own axis, not the price's", async () => {
  // The old rule split only when the candles were drawn, so this was a line
  // along the bottom of a chart scaled for dollars.
  const page = await mountExplorer({ search: "?series=close,ONCHAIN_VOL_Z" });
  const option = page.drawn()[0].option;
  assert.equal(option.yAxis.length, 2);
  assert.equal(option.series.find((one) => one.name === "close").yAxisIndex, 0);
  assert.equal(option.series.find((one) => one.name === "ONCHAIN_VOL_Z").yAxisIndex, 1);
});

test("a moving average is drawn against the price it averages", async () => {
  // Five averages of the close and the close itself are one unit and one
  // axis, which is the page's default view.
  const page = await mountExplorer({ search: "?series=close,sma_5,sma_10,sma_20,sma_30" });
  const option = page.drawn()[0].option;
  assert.ok(!Array.isArray(option.yAxis), "one unit wants one scale");
  for (const series of option.series) assert.ok(!series.yAxisIndex);
});

test("more units than a chart has sides is said, and Stack is named", async () => {
  const page = await mountExplorer({ search: "?series=close,daily_amount,switch_rate_49" });
  assert.match(page.panels()[0].sub, /These 3 units share one axis/);
  assert.match(page.panels()[0].sub, /Stack draws each series on its own/);

  // Two of them is not a crowd: the chart has already separated those.
  const two = await mountExplorer({ search: "?series=close,daily_amount" });
  assert.doesNotMatch(two.panels()[0].sub, /share one axis/);

  // And stacking is the answer, so a stacked chart does not go on offering it.
  const stacked = await mountExplorer({
    search: "?series=close,daily_amount,switch_rate_49&layout=stacked",
  });
  assert.doesNotMatch(stacked.panels()[0].sub, /share one axis/);
});

test("the candlestick says what it is in, like any other series", async () => {
  // It is four of the table's series drawn as one, under a name no dataset
  // holds, so it is the one series that can reach a chart with nothing filed
  // against its name.
  const page = await mountExplorer({ search: "?series=candles" });
  assert.match(page.panels()[0].sub, /one value per UTC day, USDT per BTC, /);
  assert.doesNotMatch(page.panels()[0].sub, /not recorded/);

  // And beside a moving average, which is the chart anybody actually draws.
  const both = await mountExplorer({ search: "?series=candles,sma_30" });
  assert.doesNotMatch(both.panels()[0].sub, /not recorded/);
  assert.match(both.panels()[0].sub, /USDT per BTC, /);
});

test("a stacked chart says it for each series on its own", async () => {
  const page = await mountExplorer({ search: "?series=close,daily_amount&layout=stacked" });
  const subs = page.panels().map((one) => one.sub);
  assert.match(subs[0], /One value per UTC day, USDT per BTC, /);
  assert.match(subs[1], /One value per UTC day, BTC, /);
});

test("the table holds only the days that have finished, and says so", async () => {
  // Every rolling feature here would otherwise be worked out from a part of a
  // day, which is not the same measure as the ones beside it.
  const page = await mountExplorer();
  assert.match(page.text("picker-sub"), /Only days that have finished/);
});

test("the picker's summary says how much is drawn, for when the panel is shut", async () => {
  // It folds, and it starts folded: a hundred names is most of a screen,
  // and what this page has to offer is the charts under them. So the one line
  // that stays visible has to answer what the list would have.
  const page = await mountExplorer();
  assert.equal(page.text("picked-count"), "5 of 45 picked");

  // How many are listed is worth saying only while the filter hides some.
  page.filter("sma");
  assert.equal(page.text("picked-count"), "5 of 45 picked, 4 of them listed");
  page.filter("");
  assert.equal(page.text("picked-count"), "5 of 45 picked");
});

test("the picker folds, and the page opens with it folded", () => {
  // A hundred names is most of a screen, and the charts under them are
  // what this page has to offer. A <details> rather than a panel and a button:
  // the folding is the browser's, it is in the tab order, and it opens on
  // Enter and on Space without the page holding any state for it.
  const html = sourceOf("explore.html");
  const found = html.match(/<details[^>]*id="panel-picker"[^>]*>/);
  assert.ok(found, "the picker is not a details");
  assert.equal(/\bopen\b/.test(found[0]), false, `it starts open: ${found[0]}`);
  // The count sits in the summary, which is the line that stays visible.
  assert.match(html, /<summary>[\s\S]*id="picked-count"[\s\S]*<\/summary>/);
});

test("the charts are told how wide the page is, and told again when it changes", async () => {
  // The grid is in the option, not in the canvas, so resizing alone would
  // leave a chart with the margins of the width the page was opened at.
  const page = await mountExplorer();
  assert.equal(page.drawn()[0].option.grid.right, 48);

  const before = page.drawn()[0];
  page.resizeTo(400);
  assert.equal(before.disposed, true, "the chart was not rebuilt");
  assert.equal(page.drawn()[0].option.grid.right, 28);
});


test("fees, coins and addresses are drawn beside the price", async () => {
  const page = await mountExplorer();
  page.choose("close", "median_fee_rate");
  assert.deepEqual(names(page.drawn()[0]), ["close", "median_fee_rate"]);
  assert.match(page.panels()[0].sub, /USDT per BTC and satoshi per virtual byte/);
  page.selection("Coins");
  assert.deepEqual(names(page.drawn()[0]), ["coins_created", "coins_spent"]);
  page.selection("Bitcoin held");
  assert.equal(names(page.drawn()[0]).length, 3);
  assert.ok(names(page.drawn()[0]).every((name) => name.startsWith("bitcoin in addresses with")));
});

test("a link that names an address band opens on it", async () => {
  const first = await mountExplorer();
  first.choose("addresses with 1000+ BTC");
  const again = await mountExplorer({ search: first.url().replace(/^[^?]*/, "") });
  assert.equal(again.text("problem"), "");
  assert.deepEqual(names(again.drawn()[0]), ["addresses with 1000+ BTC"]);
});

test("a commit older than a dataset opens without it, and its button is off", async () => {
  const { fees, coins, addresses, ...older } = sampleData();
  const page = await mountExplorer({ search: "?data=abcdef1", data: older });
  assert.equal(page.text("problem"), "");
  assert.ok(!page.listed().includes("median_fee_rate"));
  const off = page.elements.selections.children.filter((one) => one.disabled)
    .map((one) => one.textContent);
  assert.deepEqual(off, ["Fees", "Coins", "Bitcoin held"]);
});

test("an indicator is shown with its question, and found by it", async () => {
  const page = await mountExplorer({ search: "?series=close,wild_falls_21&layout=stacked" });
  const [close, falls] = page.panels();
  assert.equal(close.heading, "close");
  assert.match(close.sub, /^One value per UTC day/);
  assert.equal(falls.heading, "Are the falls wilder than the rises?");
  assert.match(falls.sub, /^wild_falls_21\. Above 0\.5 they are.*One value per UTC day/);

  page.filter("wilder");
  assert.deepEqual(page.elements.series.children.map((one) => one.textContent),
    ["wild_falls_21  ·  Are the falls wilder than the rises?"]);
  page.filter("?");
  assert.equal(page.elements.series.children.length, 20);
});

test("one chart of several series lists the questions they answer", async () => {
  const page = await mountExplorer({ search: "?series=close,vol_21,r1" });
  assert.deepEqual(page.panels()[0].asks,
    ["r1: How much did the price change today?", "vol_21: How wild are the days lately?"]);
  page.choose("close");
  assert.deepEqual(page.panels()[0].asks, []);
  page.choose("vol_21");
  assert.match(page.panels()[0].asks[0], /lately\? Higher is wilder/);
});

test("against the past year, every series is on one scale from 0 to 100", async () => {
  const page = await mountExplorer({ search: "?series=close,volume", data: sampleThatTurns() });
  assert.equal(page.elements.past.getAttribute("aria-pressed"), "false");
  page.elements.past.click();
  assert.equal(page.elements.past.getAttribute("aria-pressed"), "true");
  assert.equal(page.url(), "?series=close,volume&past=on");

  const { option } = page.drawn().at(-1);
  assert.ok(!Array.isArray(option.yAxis), "one axis");
  assert.deepEqual([option.yAxis.type, option.yAxis.min, option.yAxis.max], ["value", 0, 100]);
  const values = option.series[0].data;
  assert.ok(values.slice(0, 365).every((value) => value === null));
  assert.ok(values.slice(365).every((value) => value >= 0 && value <= 100));
  assert.match(page.panels()[0].sub, /percent of the 365 days before it on which the value was lower, linear scale\./);
  assert.match(page.panels()[0].sub, /At 50 a day is in the middle of its year\./);

  // What is about a log axis or the candles has nothing to act on.
  for (const id of ["scale", "swings", "pivots"]) assert.equal(page.elements[id].disabled, true, id);
  page.elements.past.click();
  assert.equal(page.elements.scale.disabled, false);
  assert.equal(page.url(), "?series=close,volume");
});

test("the candles are left out of the comparison, and the page says so", async () => {
  const page = await mountExplorer({ search: "?series=candles,close&past=on" });
  assert.deepEqual(names(page.drawn()[0]), ["close"]);
  assert.match(page.elements.panels.children[0].textContent, /cannot be compared with the past year/);

  const alone = await mountExplorer({ search: "?series=candles&past=on" });
  assert.equal(alone.drawn().length, 0);
  assert.equal(alone.elements.panels.children.length, 1);
});

test("a share is drawn from 0 to 1, on whichever side it is", async () => {
  const ends = (axis) => [axis.type, axis.min, axis.max];
  const alone = await mountExplorer({ search: "?series=wild_falls_21,ER_21", data: sampleThatTurns() });
  assert.deepEqual(ends(alone.drawn()[0].option.yAxis), ["value", 0, 1]);
  assert.match(alone.panels()[0].sub, /a share from 0 to 1, linear scale, as shares always are\./);

  const stacked = await mountExplorer({ search: "?series=ER_21&layout=stacked", data: sampleThatTurns() });
  assert.deepEqual(ends(stacked.drawn()[0].option.yAxis), ["value", 0, 1]);

  // The price keeps the log scale the reader asked for.
  const beside = await mountExplorer({ search: "?series=close,wild_falls_21", data: sampleThatTurns() });
  const [left, right] = beside.drawn()[0].option.yAxis;
  assert.equal(left.type, "log");
  assert.deepEqual(ends(right), ["value", 0, 1]);
});

test("three units on one axis are not held between the ends of one of them", async () => {
  const page = await mountExplorer({ search: "?series=close,volume,switch_rate_49", data: sampleThatTurns() });
  assert.notEqual(page.drawn()[0].option.yAxis.max, 1);
});

test("the share of very large transactions keeps an axis fitted to it", async () => {
  const page = await mountExplorer({ search: "?series=ONCHAIN_WHALE_SHARE,ER_21" });
  const [left, right] = page.drawn()[0].option.yAxis;
  const own = [left, right].filter((axis) => axis.max !== 1);
  assert.equal(own.length, 1, "one of the two is from 0 to 1");
});

test("a series that left the list is not offered, and a link still draws it", async () => {
  const fresh = await mountExplorer();
  for (const name of ["vol_20", "ONCHAIN_VOL_Z", "falls_share_21"]) {
    assert.ok(!fresh.listed().includes(name), name);
  }
  assert.ok(!/on-chain/.test(fresh.text("picker-sub")), fresh.text("picker-sub"));

  const page = await mountExplorer({ search: "?series=close,vol_20,ER_50" });
  assert.equal(page.text("problem"), "");
  assert.deepEqual(names(page.drawn()[0]), ["close", "ER_50", "vol_20"]);
  assert.equal(page.url(), "?series=close,ER_50,vol_20");
  const [note] = page.elements.panels.children;
  assert.equal(note.allText(), "Not in the list any more: ER_50, vol_20. A saved link still draws what it names."
    + " The most alike in the list: vol_21 for vol_20. Why they left");
  assert.match(note.children[0].getAttribute("href"), /do-indicators-repeat-each-other/);

  // In the list while it is drawn, so that it can be taken off, and then gone.
  assert.ok(page.listed().includes("vol_20"));
  page.choose("close");
  page.filter("");
  assert.ok(!page.listed().includes("vol_20"));
  assert.equal(page.panels().length, 1);
});
