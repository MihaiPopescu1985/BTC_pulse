import { test } from "node:test";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

import { IDS, idsInPage, mount, sampleData, sampleDataToToday } from "./helpers/page.js";
import { rangeFor } from "../periods.js";

const DATA = sampleData({ first: "2024-01-01", days: 400 });
const LAST = DATA.last;

test("the stub holds every element the page has, so a missing one is a failure here", () => {
  assert.deepEqual([...IDS].sort(), idsInPage());
});

test("the page draws the price and says what it is showing through", async () => {
  const page = await mount({ data: DATA });
  assert.deepEqual(Object.keys(page.charts).sort(), ["price"]);
  assert.equal(page.text("through"), LAST);
  assert.equal(page.elements.problem.hidden, true);
});

// The reported bug: with a period selected, changing the scale put the price
// and amounts charts back to all of history and dropped the period from the
// URL, because the rebuilt charts were read for a window they no longer had.
test("changing the scale keeps the period, on the chart and in the URL", async () => {
  const page = await mount({ search: `?from=2024-06-01&to=2024-07-01`, data: DATA });
  page.elements.scale.click();
  await page.settled();

  assert.equal(page.text("scale"), "Linear scale");
  assert.deepEqual(page.window("price"), { from: "2024-06-01", to: "2024-07-01" });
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
  const page = await mount({ search: `?from=2024-06-01&to=2024-07-01`, data: DATA });
  page.elements.theme.click();
  await page.settled();
  assert.deepEqual(page.window("price"), { from: "2024-06-01", to: "2024-07-01" });
});

test("a preset moves the chart and writes itself down", async () => {
  const page = await mount({ data: DATA });
  page.preset("1M").click();
  await page.settled();

  const month = page.window("price");
  assert.equal(month.to, LAST);
  assert.equal(month.from, "2025-01-04");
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

test("a link that cannot be read is reported and the page still draws", async () => {
  const page = await mount({ search: "?from=yesterday", data: DATA });
  assert.equal(page.elements.problem.hidden, false);
  assert.match(page.text("problem"), /not fully understood/);
  assert.deepEqual(Object.keys(page.charts).sort(), ["price"]);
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

/* The price is the one series on this page that the project neither parsed
 * nor licenses: it is republished as Binance served it, on Binance's terms.
 * The catalogue has always said so and the dashboard did not, which is the
 * wrong way round -- almost every reader meets the number here and the
 * catalogue never.
 *
 * Tied to the catalogue's own licence rather than to the word "Binance", so
 * that the obligation follows the fact. A series this project does license
 * would not need the sentence, and one that stopped being republished would
 * stop needing it without anybody remembering to delete a test. */
test("the panel showing data this project does not license says whose it is", async () => {
  const catalogue = JSON.parse(
    readFileSync(new URL("../../datasets/catalog.json", import.meta.url), "utf8"),
  );
  const price = catalogue.datasets.find((one) => one.file === "daily_price.json");
  assert.equal(price.license, "NOASSERTION", "the premise this test rests on");

  const host = price.source.split(",")[0].trim();
  const page = await mount({ data: DATA });
  const sub = page.text("price-sub");

  assert.ok(sub.includes(host), `the price panel never names ${host}`);
  assert.match(sub, /terms/,
    "naming the source without saying whose terms apply is the half that matters");
});

test("the plot says what it plots", () => {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const labels = [...html.matchAll(/id="plot-([a-z]+)"[^>]*aria-label="([^"]+)"/g)]
    .map(([, id, label]) => [id, label]);
  assert.deepEqual(labels.map(([id]) => id), ["price"]);
  assert.match(labels[0][1], /open, high, low and close in USDT/);
});

// --- the day that has not finished ------------------------------------------
//
// A dashboard whose newest point is yesterday reads as one nobody is keeping,
// which is what this is for. What it cannot do is let the part-day be counted:
// two thirds of a day's transactions is not a quiet day, and a window, an
// average or a comparison made of it would be wrong by the evening. So the day
// is drawn and set apart, and `published.price` and the rest still hold only
// the days that are over.

const LIVE = sampleDataToToday({ days: 400 });
const dayAt = (date) => Date.parse(`${date}T00:00:00Z`);

test("the chart draws the day in progress", async () => {
  const page = await mount({ data: LIVE });
  const { series, xAxis } = page.charts.price.option;
  assert.equal(series[0].data.at(-1).value[0], dayAt(LIVE.today), "the candle is today's");
  // The window has to reach it as well, or the point that says the page is
  // alive is drawn a day beyond the right-hand edge.
  assert.ok(xAxis.max >= dayAt(LIVE.today), "it stops short of the day it is drawing");
});

test("the day in progress is shaded, and the candle for it is an outline", async () => {
  const page = await mount({ data: LIVE });
  const [[from, to]] = page.charts.price.option.series[0].markArea.data;
  const half = 12 * 60 * 60 * 1000;
  assert.equal(from.xAxis, dayAt(LIVE.today) - half,
    "it shades the column today's point sits in, not the span after it");
  assert.equal(to.xAxis - from.xAxis, 24 * 60 * 60 * 1000, "it shades one day");
  // A band that begins where the axis ends is a band nobody sees.
  assert.ok(page.charts.price.option.xAxis.max >= to.xAxis, "it shades past its own right-hand edge");
  // The axis reaching far enough is half of it. What a reader looks through is
  // the zoom, and a window asked to end at the running day's midnight ends
  // where that day's column begins -- so the band, and the mark inside it,
  // sit off the right-hand edge. Nothing in the option says so: it took
  // opening the page to see that the shading was not there.
  const last = page.charts.price.dispatched.filter((one) => one.type === "dataZoom").at(-1);
  assert.ok(last.endValue > dayAt(LIVE.today),
    "it is zoomed to the midnight that opens the running day, not past it");

  const candle = page.charts.price.option.series[0].data.at(-1);
  assert.equal(candle.itemStyle.borderType, "dashed", "today's candle is not a finished one");
  const before = page.charts.price.option.series[0].data.at(-2);
  assert.equal(before.itemStyle, undefined, "and a finished day is left alone");
});

test("the chart says the shaded day is still running", async () => {
  const page = await mount({ data: LIVE });
  assert.match(page.text("price-sub"), /The shaded day is still running\./);
  assert.match(page.text("running"), new RegExp(`${LIVE.today} is under way`));
  assert.match(page.text("through"), /\d{4}-\d{2}-\d{2}/, "through is still a finished day");
  assert.notEqual(page.text("through"), LIVE.today);
});

// The reason the part-day is kept out of the rows and added by the charts
// alone: this panel takes the newest window there is, and a window of four
// days and a fragment is not five days.
test("nothing is computed from the day in progress", async () => {
  const page = await mount({ data: LIVE });
  const asked = page.elements["similar-day"].value;
  assert.notEqual(asked, LIVE.today, "the newest window ends on a day that finished");
  for (const match of page.matches()) {
    assert.ok(!match.window.includes(LIVE.today), `${match.window} holds the running day`);
  }
  assert.match(page.text("similar-sub"), /windows ending before /);
  // Nor may a reader ask for one: the charts run to the day in progress and
  // this does not, because a window is made of days that are over.
  assert.notEqual(page.elements["similar-day"].max, LIVE.today);
  assert.equal(page.elements["similar-day"].max, page.text("through"));
});

// The charts reach half a day past the running day's midnight so its column
// fits. A window read back off that view must still name a day the data has,
// whatever padding the charts are given to make the shading visible.
test("no window names a day past the last one there is", async () => {
  const page = await mount({ data: LIVE });
  for (const name of ["All", "1Y", "1M"]) {
    page.preset(name).click();
    await page.settled();
    const asked = new URLSearchParams(page.url().split("?")[1] ?? "");
    assert.ok(asked.get("to") <= LIVE.today, `${name} ends on ${asked.get("to")}`);
  }

  // A preset writes the days it asked for. A drag is read back off the view,
  // which is where the padding lives, so this is the path that can name a day
  // the data has never had.
  const chart = page.charts.price;
  chart.zoom = { start: 80, end: 100 };
  chart.handlers.dataZoom({});
  await page.settled();
  const dragged = new URLSearchParams(page.url().split("?")[1] ?? "");
  assert.equal(dragged.get("to"), LIVE.today, "a drag to the edge ends on the last day");
});

test("the page says when the datasets were last written", async () => {
  const page = await mount({ data: LIVE, generated: "2026-12-18T15:58:20Z" });
  assert.equal(page.text("synced"), "Datasets last written at 2026-12-18 15:58 UTC.");
});

/* Read from the catalogue, which `datagen` writes in the same pass as the
 * datasets, and never from the `last-modified` header. GitHub Pages stamps
 * every file with the time the site was deployed, so the header says a
 * week-old dataset is minutes old whenever anything at all is pushed -- and
 * telling a live sync from a dead one is the only thing this figure is for. */
test("a header from the host cannot pass for a sync that never ran", async () => {
  const page = await mount({
    data: LIVE,
    modified: "Fri, 18 Dec 2026 15:58:20 GMT",
    generated: null,
  });
  assert.equal(page.text("synced"), "", "the deploy time is not the write time");
  assert.equal(page.text("fig-price-under"), "");
});

// Said only when the catalogue says it. Nothing invented, and no sentence
// left half written around a value that is not there.
test("a host with no catalogue at all leaves the page saying nothing", async () => {
  const page = await mount({ data: LIVE, catalog: false });
  assert.equal(page.text("synced"), "");
  assert.equal(page.text("fig-price-under"), "");
});

/* What a card says under its figure. It used to be the day and whether that
 * day had finished; it is now how long ago the data was written, which is
 * the thing a reader glancing at a figure cannot get anywhere else. The
 * minute is the title, for whoever is checking rather than glancing. */
test("each card says how long ago the data was written, and when exactly", async () => {
  const page = await mount({ data: LIVE, generated: "2026-12-18T15:58:20Z" });
  for (const id of ["fig-price-under", "fig-amount-under", "fig-transactions-under"]) {
    assert.match(page.text(id), /^synced (just now|\d+[mhd] ago)$/, id);
    assert.equal(page.elements[id].title, "Datasets last written 2026-12-18 15:58 UTC", id);
  }
});

// Pinned data stopped being written long before the clock the page is reading,
// so there is no day in progress in it and nothing to set apart.
test("data that holds no part-day is drawn without any of this", async () => {
  const page = await mount({ search: ``, data: DATA });
  assert.equal(page.charts.price.option.series[0].markArea, undefined);
  const candle = page.charts.price.option.series[0].data.at(-1);
  assert.ok(Array.isArray(candle), "every candle is a finished one");
  assert.equal(page.text("running"), "");
  assert.doesNotMatch(page.text("price-sub"), /still running/);
  // Pinned data: the catalogue pinned beside it says when that snapshot was
  // written, which is the honest answer and is a long time ago.
  assert.equal(page.text("fig-price-under"), "");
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
  const page = await mount({ search: ``, data: DATA });
  const [match] = page.matches();
  const [from, to] = match.window.split(" to ");

  const link = new URLSearchParams(match.href.split("?")[1]);
  assert.ok(link.get("from") < from, "a month before it");
  assert.ok(link.get("to") > to, "and a month after, so it is not alone on the chart");

  assert.equal(match.show(), true, "the click is caught rather than reloading the page");
  assert.deepEqual(page.window("price"), { from: link.get("from"), to: link.get("to") });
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
test("the query window survives a change of scale", async () => {
  const page = await mount({ search: "?q=2024-12-01&qlen=10", data: DATA });
  page.elements.scale.click();
  await page.settled();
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

test("the price is quoted in the token the dataset's pair quotes", async () => {
  // The dataset is Binance's BTCUSDT, so the quote is USDT and not a dollar.
  // Every page drawing this price has to say the same thing about it, or the
  // site contradicts itself about one number.
  const page = await mount();
  assert.match(page.text("fig-price"), / USDT$/);
  assert.match(page.text("price-sub"), /in USDT/);
  assert.doesNotMatch(page.text("fig-price"), /\$/);
  assert.doesNotMatch(page.text("price-sub"), /dollar/i);

  // The amount beside it is bitcoin, and reads the same way round.
  assert.match(page.text("fig-amount"), / BTC$/);

  // And the tooltip, which is where a reader checks one day against the
  // sentence above the chart.
  // `value` as well as `data`, because that is how ECharts hands a point over:
  // the item the series was given, and the numbers it was given as.
  const day = [Date.UTC(2024, 0, 10), 40000, 41000, 39500, 41500];
  const tooltip = page.charts.price.option.tooltip.formatter([
    { seriesType: "candlestick", data: day, value: day },
  ]);
  assert.match(tooltip, /USDT/);
  assert.doesNotMatch(tooltip, /\$/);
});

const PIN = "a".repeat(40);

// ---- the coins -------------------------------------------------------------

// ---- the addresses ----------------------------------------------------------

// ---- the chance of the day --------------------------------------------------

test("the forecast panel gives today's chance and says when it is decided", async () => {
  const page = await mount({ data: sampleDataToToday() });
  assert.equal(page.elements["panel-forecast"].hidden, false);
  assert.match(page.text("forecast-chance"),
    /^Today, .*, has a 75% chance of travelling further than usual, up or down\. .* The second rule gives it 62%\.$/);
  assert.match(page.text("forecast-decided"), /2 January 2028.*30 December 2029.*the second rule with the first/);
});

test("the score is a table once there are days to score, and no table before", async () => {
  const before = await mount({ data: DATA });
  assert.equal(before.elements["forecast-table"].hidden, true);
  assert.match(before.text("forecast-score"), /^The score starts with 4 January 2027\./);

  // Pinned to a clock past those days, which the page's own clock is not yet.
  const real = Date;
  globalThis.Date = class extends real {
    constructor(...given) { super(...(given.length === 0 ? ["2027-01-20T12:00:00Z"] : given)); }
  };
  try {
    const forecast = [
      { date: "2027-01-04", chance: 0.75, further: true },
      { date: "2027-01-05", chance: 0.75, further: false },
    ];
    const forecast2 = forecast.map((row, index) => ({ ...row, chance: [0.8, 0.4][index] }));
    const page = await mount({ data: { ...DATA, forecast, forecast2 } });
    assert.equal(page.elements["forecast-table"].hidden, false);
    assert.match(page.text("forecast-score"), /^2 days are scored, from 4 January 2027 to 5 January 2027\./);
    assert.deepEqual(page.elements["forecast-list"].children.map((row) => row.children.map((cell) => cell.textContent)), [
      ["The first rule", "0.313", "50%"],
      ["The second rule", "0.100", "100%"],
      ["The calendar alone", "0.254", "50%"],
      ["The same chance every day", "0.250", "50%"],
    ]);
  } finally {
    globalThis.Date = real;
  }
});

test("the chart is not cut short by the forecasts starting late", async () => {
  // Their only day is today, so none of their days is over.
  const live = sampleDataToToday();
  const page = await mount({ data: { ...live, forecast: live.forecast.slice(-1), forecast2: live.forecast2.slice(-1) } });
  assert.equal(page.elements.problem.hidden, true);
  assert.equal(page.text("through"), live.price.at(-2).timestamp);
});

test("a link pinned to data older than the forecasts has no such panel", async () => {
  const page = await mount({ search: `?data=${PIN}`, data: { ...DATA, forecast: undefined, forecast2: undefined } });
  assert.equal(page.elements["panel-forecast"].hidden, true);
  assert.equal(page.elements.problem.hidden, true);
});

test("a link pinned to data with the first rule only shows that rule", async () => {
  const page = await mount({ search: `?data=${PIN}`, data: { ...DATA, forecast2: undefined } });
  assert.equal(page.elements["panel-forecast"].hidden, false);
  assert.equal(page.elements.problem.hidden, true);
  assert.match(page.text("forecast-chance"), /75% chance/);
  assert.doesNotMatch(page.text("forecast-chance"), /second rule/);
});

// ---- links to the charts that left -----------------------------------------

test("a link to a chart that is in the explorer leads there, and draws nothing here", async () => {
  const page = await mount({
    search: `?charts=fees%2Ccoins&from=2024-06-01&to=2024-07-01&data=${PIN}`, data: DATA });
  assert.equal(page.sentTo, "explore.html?from=2024-06-01&to=2024-07-01"
    + `&series=median_fee_rate,coins_created,coins_spent&data=${PIN}`);
  assert.deepEqual(page.asked(), [], "nothing is downloaded on the way");
  assert.deepEqual(page.charts, {});
});

test("a link to the price stays, and so does one that names no chart", async () => {
  for (const search of ["?charts=price&from=2024-06-01&to=2024-07-01", "?from=2024-06-01&to=2024-07-01"]) {
    const page = await mount({ search, data: DATA });
    assert.equal(page.sentTo, null);
    assert.equal(page.elements.problem.hidden, true);
    assert.deepEqual(page.window("price"), { from: "2024-06-01", to: "2024-07-01" });
  }
});

test("a link that asks about a week stays, and says where its charts are", async () => {
  const page = await mount({ search: "?charts=price,bands&q=2024-12-01", data: DATA });
  assert.equal(page.sentTo, null);
  assert.match(page.text("problem"), /charts that are in the explorer now/);
  assert.equal(page.elements["similar-day"].value, "2024-12-01");
});

test("a period from before the price is cut at its first day, or replaced", async () => {
  const wide = await mount({ search: "?from=2009-01-03&to=2024-07-01", data: DATA });
  assert.deepEqual(wide.window("price"), { from: DATA.first, to: "2024-07-01" });
  assert.equal(wide.elements.problem.hidden, true);

  const before = await mount({ search: "?from=2010-01-01&to=2011-01-01", data: DATA });
  assert.match(before.text("problem"), /The price starts on 1 January 2024\. The explorer has the days before it\./);
  assert.deepEqual(before.window("price"), rangeFor("1M", { first: DATA.first, last: LAST }));
});

test("only the files the page uses are downloaded", async () => {
  const page = await mount({ data: DATA });
  assert.deepEqual(page.asked().map((url) => url.split("/").pop()).sort(), [
    "catalog.json", "daily_amounts.json", "daily_price.json", "daily_range_forecast.json",
    "daily_range_forecast_2.json", "daily_tx_size.json"]);
});

test("the explorer opens on the commit the page is pinned to", async () => {
  const pinned = await mount({ search: `?data=${PIN}`, data: DATA });
  assert.equal(pinned.elements.explorer.href, `explore.html?data=${PIN}`);
  const live = await mount({ data: DATA });
  assert.equal(live.elements.explorer.href, "explore.html");
});
