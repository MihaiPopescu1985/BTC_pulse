// The dashboard: up to six charts on one time axis, drawn from the published
// datasets every time the page is opened.
//
// Nothing here is stored or precomputed. The page fetches the files,
// drops the day still being filled, and draws what is left.

import { MEASURES, describeAddresses } from "./addresses.js";
import { bucketCounts, bucketEnds, pickDetail, pointsFor } from "./buckets.js";
import { changeText, describeCoins } from "./coins.js";
import { loadPublished, timeSince, timeSinceBrief } from "./data.js";
import { describeFees, rateText } from "./fees.js";
import { DECIDED_AFTER, describeForecast, describeScore, describeSecond, scoreOf } from "./forecast.js";
import { DEFAULT_PERIOD, PRESET_NAMES, presetFor, rangeFor } from "./periods.js";
import { at, bandsChart, candleChart, changeChart, compact, grouped, lineChart, token } from "./plots.js";
import { installCopyLink, showPinned } from "./pin.js";
import { describeSearch, mostSimilar, queryWindow } from "./similar.js";
import { installTheme } from "./theme.js";
import {
  ADDRESS_MEASURES, CHARTS, DEFAULT_CHARTS, QUERY_LENGTHS, readState, writeSearch,
} from "./url-state.js";

const MS_PER_DAY = 86400000;
const GROUP = "btc";

// The pair the price dataset is built from is BTCUSDT, so the quote is the
// token. It sits after the figure rather than before it, the way the amount
// card beside it already reads.
const money = (value) => `${grouped.format(value)} USDT`;
const longDay = (date) => new Date(at(date)).toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

const say = (id, text) => { document.getElementById(id).textContent = text; };

// ---- the page --------------------------------------------------------------

// Read before loading: the link decides which copy of the datasets is read.
const asked = readState(location.search, { known: CHARTS });
if (asked.issues.length > 0) {
  const note = document.getElementById("problem");
  note.hidden = false;
  note.textContent = `This link was not fully understood: ${asked.issues.join("; ")}.`;
}

// The datasets that came after the first links to this page were copied.
const LATER = ["addresses", "fees", "coins"];
const published = await loadPublished({
  commit: asked.state.data, describing: true, also: [...LATER, "forecast", "forecast2"],
});
const { coverage } = published;

// A commit from before one of those was published does not have it, and its
// links still open: the page then has no such chart and no button for one.
const available = CHARTS.filter((id) => !LATER.includes(id) || published[id] !== null);
const byDefault = DEFAULT_CHARTS.filter((id) => available.includes(id));

// The day in progress, where there is one. Drawn on every chart and counted on
// none: `published.price` and the rest hold only days that are over, so the
// similarity search still compares five finished days with five finished days.
const { running } = published;
const runningDay = Object.values(running).some(Boolean)
  ? coverage.today
  : null;
// The charts reach to the day being drawn, not to the last one that finished,
// or the point that says the page is alive would be outside the window.
const lastDrawn = runningDay ?? coverage.through;

const view = {
  from: at(published.bands.rows[0].date),
  // Half a day past the last midnight when that day is still running: a daily
  // point is drawn centred on its midnight, so the column the running day
  // occupies reaches half a day beyond it, and an axis that stops at the
  // midnight stops halfway through the thing the page is there to show.
  to: at(lastDrawn) + (runningDay ? MS_PER_DAY / 2 : 0),
  width: innerWidth,
};
const spanDays = (view.to - view.from) / MS_PER_DAY;

// The newest there is, which is the day in progress when the page is live and
// the last finished day when it is pinned. A figure that is still moving says
// so, because "transactions on 18 December" read off two thirds of a day is a
// number that will be wrong by the evening.
const newest = (rows, row) => row ?? rows.at(-1);
const lastPrice = newest(published.price, running.price);
const lastBands = newest(published.bands.rows, running.bands);
const lastAmount = newest(published.amounts, running.amounts);
const transactions = lastBands.counts.reduce((sum, count) => sum + count, 0);
// What the three cards say under the figure: how long ago the datasets were
// written, and nothing else. It used to be the day and whether that day had
// finished -- "close so far on 23 December 2026, a day still running" -- which
// is the longest line on the page and said the same thing three times over.
// The day is in the footer and the running day is drawn shaded; what a reader
// glancing at a figure cannot get anywhere else is whether it is fresh.
//
// The exact minute is the title rather than the text, because a card is read
// at a glance and the minute is read when somebody is checking.
const exact = published.source.written === null
  ? null
  : `${published.source.written.toISOString().slice(0, 16).replace("T", " ")} UTC`;
const freshness = timeSinceBrief(published.source.written);

function under(id) {
  const node = document.getElementById(id);
  node.textContent = freshness === null ? "" : `synced ${freshness}`;
  if (exact !== null) node.title = `Datasets last written ${exact}`;
}

say("fig-price", money(lastPrice.close));
say("fig-transactions", grouped.format(transactions));
say("fig-amount", `${compact(lastAmount.amount)} BTC`);
for (const id of ["fig-price-under", "fig-transactions-under", "fig-amount-under"]) under(id);

// 1.8 asked for this: a stale site is indistinguishable from a healthy one
// unless the page says which day it is actually showing.
say("through", coverage.through);
say("running", runningDay === null
  ? ""
  : `${runningDay} is under way and is drawn shaded, apart from the days that `
    + "finished; nothing is counted from it.");
// Which day the data reaches says nothing about whether anyone is still
// running the sync: a page that stopped being fed a week ago and a page read
// an hour into a young day both end on a day that is not today.
// The cards carry how long ago; this carries the minute it happened, so the
// page says each of the two once rather than the pair of them four times.
const synced = timeSince(published.source.written);
say("synced", synced === null ? "" : `Datasets last written at ${exact}.`);
say("coverage",
  `price ${grouped.format(coverage.price.days)} days from ${coverage.price.first}; ` +
  `on-chain ${grouped.format(coverage.bands.days)} days from ${coverage.bands.first}`);
if (coverage.issues.length > 0) {
  const problem = document.getElementById("problem");
  problem.hidden = false;
  problem.textContent = coverage.issues.join(" ");
}

const bounds = { first: published.bands.rows[0].date, last: lastDrawn };

showPinned(document.getElementById("pinned"), published.source, coverage.through);

let detail = pickDetail(spanDays);
let scale = asked.state.scale;
// Which of its two measures the addresses chart draws.
let measure = asked.state.addresses;
// The window the page is showing. Everything that draws reads it, so it is
// declared before anything that draws.
let current = { from: asked.state.from, to: asked.state.to };
// Declared here rather than beside settle(): applyLayout() runs before that
// point and would reach it in its temporal dead zone.
let pending = 0;

// One entry per chart the URL can name. The id is the id in the link, so the
// two cannot drift apart.
/** The rows a chart draws: the finished days, and the one still running. */
const withRunning = (rows, row) => (row ? [...rows, row] : rows);

/** Which midnight a chart shades, or null when it is drawing finished days. */
const shaded = (row) => (row ? at(row.date) : null);

const BUILDERS = {
  // Candles rather than a line of closes: what the day did, not only where it
  // ended. ECharts reads a candle as [open, close, low, high], in that order.
  price: () => candleChart({
    data: withRunning(published.price, running.price)
      .map((row) => [at(row.date), row.open, row.close, row.low, row.high]),
    unit: (value) => `${compact(value)} USDT`,
    view, scale, running: shaded(running.price),
  }),
  amounts: () => lineChart({
    // A log axis has no room for a zero, so a day with no outputs is dropped
    // rather than drawn at minus infinity. On a linear axis it belongs.
    data: withRunning(published.amounts, running.amounts)
      .filter((row) => scale === "linear" || row.amount > 0)
      .map((row) => [at(row.date), row.amount]),
    colour: token("--ink"),
    format: compact,
    unit: (value) => `${compact(value)} BTC`,
    view, scale, running: shaded(running.amounts),
  }),
  bands: () => bandsChart({
    labels: published.bands.labels,
    buckets: windowBuckets(),
    view, scale,
    // Only while the buckets are days. A week or a month holding the running
    // day is a bucket that is short for the same reason, and the shading would
    // name one day of the several it stands for.
    running: detail === "day" ? shaded(running.bands) : null,
  }),
  addresses: () => bandsChart({
    labels: published.bands.labels,
    buckets: windowEnds(),
    view, scale, text: MEASURES[measure].text,
    // At any detail: a point here is the last day of its period, so the newest
    // one is the running day itself.
    running: shaded(running.addresses),
  }),
  fees: () => lineChart({
    // Blank rather than dropped where there is nothing to draw: the median was
    // zero on many days until 2012, and a line drawn across them would show a
    // rate that no typical transaction paid.
    data: withRunning(published.fees, running.fees)
      .map((row) => [at(row.date), scale === "log" && row.medianRate === 0 ? null : row.medianRate]),
    colour: token("--ink"),
    format: compact,
    unit: rateText,
    view, scale, running: shaded(running.fees),
  }),
  coins: () => changeChart({
    data: withRunning(published.coins, running.coins)
      .map((row) => [at(row.date), row.created - row.spent]),
    colour: token("--ink"),
    format: compact,
    unit: changeText,
    view, running: shaded(running.coins),
  }),
};

// The stack holds the window, not the history. Bucketing alone is not enough:
// at day detail every one of the 6,548 days would be in the series again, and
// spike 1.3 measured that at 193 ms a zoom step. filterMode is 'none' on a
// stack, so the slicing has to happen here.
function inWindow(rows) {
  const from = current.from ? at(current.from) : view.from;
  const to = current.to ? at(current.to) : view.to;
  // A margin either side, so the areas reach the edges instead of stopping
  // short of them.
  const margin = 35 * MS_PER_DAY;
  return rows.filter((row) => {
    const when = at(row.date);
    return when >= from - margin && when <= to + margin;
  });
}

const windowBuckets = () => bucketCounts(
  inWindow(withRunning(published.bands.rows, running.bands)), detail,
);

const windowEnds = () => bucketEnds(
  inWindow(withRunning(published.addresses, running.addresses))
    .map((row) => ({ date: row.date, counts: MEASURES[measure].counts(row) })),
  detail,
);

// The charts that have been on screen. One is made the first time it is shown:
// a panel that is hidden has no size to make a chart in.
const charts = [];
const panels = new Map();
function entryOf(id) {
  if (!panels.has(id)) {
    const panel = document.getElementById(`panel-${id}`);
    panel.hidden = false;
    const chart = echarts.init(document.getElementById(`plot-${id}`));
    const entry = { id, chart, build: BUILDERS[id], panel };
    chart.setOption(entry.build());
    // Wrapped, not passed: ECharts hands the handler an event, and settle()
    // reads its first argument as "the page did this".
    chart.on("dataZoom", () => { if (!echoing) settle(); });
    charts.push(entry);
    panels.set(id, entry);
  }
  return panels.get(id);
}

function describeBands() {
  const buckets = windowBuckets();
  const per = { day: "day", week: "week", month: "month" }[detail];
  say("bands-sub",
    `Main-chain transactions per UTC ${per}, in eight bands from ` +
    `${published.bands.labels[0]} to ${published.bands.labels.at(-1)}, ` +
    `${scale} scale. ` +
    `${grouped.format(pointsFor(buckets, published.bands.labels.length))} points.` +
    stillRunning());
}
describeBands();

function describeHoldings() {
  if (!available.includes("addresses")) return;
  const end = { day: "each UTC day", week: "each week", month: "each month" }[detail];
  const { labels } = published.bands;
  say("addresses-sub",
    `${describeAddresses(published.addresses, labels, longDay)} An address is not a person: `
    + "one person can have many, and one address of an exchange can hold the bitcoin of many people. "
    + `The lines are ${MEASURES[measure].lines} at the end of ${end}, in eight bands by how much `
    + `an address holds, from ${labels[0]} to ${labels.at(-1)}, ${scale} scale.`
    + stillRunning());
}
describeHoldings();

// The scale is in the subtitle because a price read off a log axis and one
// read off a linear axis are not the same picture to anybody skimming, and by
// then the button that changed it is three panels up the page.
/** What every chart drawing the day in progress has to add to what it says. */
function stillRunning() {
  return runningDay === null ? "" : " The shaded day is still running.";
}

// Where the price comes from belongs on the panel showing it, not only in the
// catalogue. Every other series here is parsed from the chain this project
// reads itself; this one is republished as somebody else served it, and the
// terms are theirs. The catalogue carries the full sentence and the Data link
// in the header reaches it; what the dashboard owes a reader is that there is
// a sentence to go and read, met where the number is met.
function describePrice() {
  say("price-sub",
    `Daily open, high, low and close in USDT, UTC days, ${scale} scale. `
    + "From Binance (BTCUSDT), not this project's node, and on Binance's terms "
    + "rather than this project's. "
    + "A hollow candle is a day that closed above its open."
    + stillRunning());
}
describePrice();

function describeAmounts() {
  say("amounts-sub",
    `Total bitcoin in transaction outputs per UTC day, ${scale} scale.`
    + stillRunning());
}
describeAmounts();

function describeFeeRate() {
  if (!available.includes("fees")) return;
  // Said only over a period that has such days, which the recent ones do not.
  const blank = scale === "log" && published.fees.some((row) => row.medianRate === 0
    && row.date >= (current.from ?? bounds.first) && row.date <= (current.to ?? bounds.last));
  say("fees-sub",
    `${describeFees(published.fees, longDay)} The line is that median rate for every UTC day, `
    + `in satoshi per virtual byte (sat/vB), ${scale} scale.`
    + (blank ? " Days with a median of zero cannot be drawn on it, and are left blank." : "")
    + stillRunning());
}
describeFeeRate();

// Said once: neither the period nor the scale button changes any of it, a log
// scale having nothing below zero.
if (available.includes("coins")) {
  say("coins-sub",
    `${describeCoins(published.coins, longDay)} The line is the coins created less the coins spent, `
    + "per UTC day: above zero is splitting, below is merging. A coin is one output that can be "
    + "spent, whatever it is worth. Always on a linear scale."
    + stillRunning());
}

// The two charts of bands are rebuilt for the window the reader is looking at: a
// new level of detail when the span crosses a threshold, and new data whenever
// the window moves, because what they hold is what they cost.
function rebuildBands() {
  detail = pickDetail((at(current.to ?? bounds.last) - at(current.from ?? bounds.first)) / MS_PER_DAY);
  for (const id of ["bands", "addresses"]) {
    const chart = panels.get(id)?.chart;
    if (!chart) continue;
    const { series, yAxis } = BUILDERS[id]();
    // The axis with them, since its step follows from what is drawn.
    chart.setOption({ series, yAxis });
  }
  describeBands();
  describeHoldings();
}

// ---- the period, which lives in the URL ------------------------------------

const asDay = (ms) => new Date(ms).toISOString().slice(0, 10);

// The axis is pinned to the whole range on every chart, so the window is read
// back as a fraction of it. Percentages are always present; startValue and
// endValue are not set by every kind of zoom, and reading them would leave the
// bands at the wrong level of detail after a drag.
function shownEntries() {
  return shown.map(entryOf);
}

function windowMs() {
  // Read from a chart that is actually on screen: a hidden one is not
  // necessarily in step, and after this change it is deliberately not.
  const [zoom] = shownEntries()[0].chart.getOption().dataZoom;
  const whole = view.to - view.from;
  return {
    from: view.from + (whole * (zoom.start ?? 0)) / 100,
    to: view.from + (whole * (zoom.end ?? 100)) / 100,
  };
}

// Always spelled out, the whole range included. A link that leaves the period
// off means the default period now, so all of history has to be able to say
// that it is all of history; presetFor lights `All` for the days themselves.
function currentRange() {
  const visible = windowMs();
  return {
    from: asDay(Math.max(visible.from, view.from)),
    // Against the last day there is, not against the axis, which runs past it
    // by however much the running day's column needs. Half a day still reads
    // as that day, so this changes nothing as the padding stands; it is what
    // keeps the padding free to change without the window naming a day the
    // data has never had.
    to: asDay(Math.min(visible.to, at(bounds.last))),
  };
}

let programmatic = false;
// A dispatched zoom comes straight back as a dataZoom event. While this is up
// the event is known to be the page's own echo, so a link is not rewritten
// into a canonical form the reader did not ask for.
let echoing = false;

// Dispatched to each visible chart rather than left to echarts.connect. A
// chart whose panel is hidden has no size, and propagation through the group
// stopped there: with price switched off, a link's period reached the bands
// and never reached the amounts.
/** How far right a window ending on `day` reaches: its midnight, or the far
 * side of its column when the day is still being written. */
const edgeOf = (day) => at(day) + (day === runningDay ? MS_PER_DAY / 2 : 0);

function applyRange(range) {
  programmatic = true;
  current = { from: range.from ?? null, to: range.to ?? null };
  echoing = true;
  for (const entry of shownEntries()) {
    entry.chart.dispatchAction({
      type: "dataZoom",
      startValue: range.from ? at(range.from) : view.from,
      // The axis reaching past the running day does not help on its own: the
      // zoom is what the reader is looking through, and a zoom asked to end at
      // that day's midnight ends where its column begins.
      endValue: range.to ? edgeOf(range.to) : view.to,
    });
  }
  echoing = false;
  reflect(current);
  settle(true);
}

// Replacing an option leaves the chart with no zoom on it: it is a new chart
// that happens to sit in the same box, and it shows all of history. Every path
// that rebuilds an option goes through here, so the window is given back in
// the same breath and a redrawn chart is never the odd one out.
function redraw(entries) {
  for (const entry of entries) entry.chart.setOption(entry.build(), true);
  applyRange(current);
}

const presetButtons = new Map();
function reflect(range) {
  const active = presetFor(range, bounds);
  for (const [name, button] of presetButtons) {
    button.setAttribute("aria-pressed", String(name === active));
  }
}

const presets = document.getElementById("presets");
for (const name of PRESET_NAMES) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = name;
  button.setAttribute("aria-pressed", "false");
  button.addEventListener("click", () => {
    const range = rangeFor(name, bounds);
    applyRange(range);
    writeUrl(range);
  });
  presets.append(button);
  presetButtons.set(name, button);
}

let shown = asked.state.charts.filter((id) => available.includes(id));
if (shown.length === 0) {
  // The link asked only for charts of data that its commit does not have.
  shown = [...byDefault];
  const note = document.getElementById("problem");
  note.hidden = false;
  note.textContent = "The data this link is pinned to is older than the chart it asks for, so it shows the others.";
}

// Declared up here rather than beside the panel below, so that writeUrl can
// name it: the query window travels in every link the page writes, including
// the ones written before a reader has touched the search.
const query = { day: asked.state.q, length: asked.state.qlen };

// Everything the URL holds, in one place. Three things write a link -- the
// address bar, the Copy button and each match in the table -- and a key that
// one of them forgot would silently drop out of that link alone.
function urlState(range = current) {
  return {
    from: range.from, to: range.to, scale, data: asked.state.data,
    // What the default comes to in this data reads as the default, also where
    // one of its charts is missing.
    charts: shown.join() === byDefault.join() ? DEFAULT_CHARTS : shown,
    q: query.day, qlen: query.length, addresses: measure,
  };
}

// replaceState, not pushState: dragging a zoom would otherwise fill the back
// button with every intermediate range the drag passed through.
function writeUrl(range = currentRange()) {
  // The pin travels with the link: a snapshot that silently unpinned itself
  // when the reader moved the zoom would be worse than no snapshot.
  const search = writeSearch(urlState(range));
  history.replaceState(null, "", search === "" ? location.pathname : search);
}

// ---- which charts, in which order ------------------------------------------

const stack = document.getElementById("panels");

function applyLayout() {
  for (const id of shown) {
    const entry = entryOf(id);
    entry.panel.hidden = false;
    // Appending an element that is already in the parent moves it, so putting
    // them back in order is the whole reordering.
    stack.append(entry.panel);
    entry.chart.group = GROUP;
    entry.chart.resize();
  }
  for (const id of CHARTS) {
    if (shown.includes(id)) continue;
    document.getElementById(`panel-${id}`).hidden = true;
    // Out of the group while hidden, so a zero-sized chart is never in the way
    // of an action meant for the others.
    if (panels.has(id)) panels.get(id).chart.group = "";
  }
  echarts.connect(GROUP);
  // A chart that has just reappeared was not following along while it was
  // hidden, so it is told the period rather than left showing all of history
  // beside charts showing a month.
  applyRange(current);
  for (const [id, button] of chartButtons) {
    button.setAttribute("aria-pressed", String(shown.includes(id)));
    // The last one standing cannot be turned off: an empty dashboard is not a
    // view anybody asked for, and the URL has no way to say it.
    button.disabled = shown.length === 1 && shown.includes(id);
  }
}

const LABELS = { price: "Price", amounts: "Amounts", bands: "Bands", addresses: "Addresses", fees: "Fees", coins: "Coins" };
const chartButtons = new Map();
const chartControls = document.getElementById("charts");
for (const id of available) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = LABELS[id];
  button.addEventListener("click", () => {
    shown = shown.includes(id)
      ? shown.filter((name) => name !== id)
      // Put it back where it belongs rather than at the end, so toggling a
      // chart off and on again does not quietly reorder the page.
      : available.filter((name) => shown.includes(name) || name === id);
    applyLayout();
    writeUrl();
  });
  chartControls.append(button);
  chartButtons.set(id, button);
}

// Which of the two the addresses chart draws. A second axis would put both on
// one picture and let them cross where nothing happened.
const measureControls = document.getElementById("addresses-measure");
const measureButtons = new Map();
const reflectMeasure = () => {
  for (const [name, button] of measureButtons) {
    button.setAttribute("aria-pressed", String(name === measure));
  }
};
for (const name of ADDRESS_MEASURES) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = { number: "Number of addresses", bitcoin: "Bitcoin they hold" }[name];
  button.addEventListener("click", () => {
    measure = name;
    reflectMeasure();
    redraw([panels.get("addresses")]);
    describeHoldings();
    writeUrl(current);
  });
  measureControls.append(button);
  measureButtons.set(name, button);
}
reflectMeasure();

const scaleButton = document.getElementById("scale");
function reflectScale() {
  scaleButton.textContent = scale === "log" ? "Log scale" : "Linear scale";
  scaleButton.setAttribute("aria-pressed", String(scale === "log"));
}
scaleButton.addEventListener("click", () => {
  scale = scale === "log" ? "linear" : "log";
  reflectScale();
  redraw(charts);
  // All that follow the button say which scale they are on. A count of transactions, a price
  // and an amount of bitcoin are none of them the same number read off a log
  // axis as off a linear one, and by here the button is panels away.
  //
  // Only the subtitles. The labels on the plots themselves say what is
  // plotted and not how, because a reader hears the subtitle beside them and
  // two descriptions of one chart are two things that can come to disagree.
  describeBands();
  describeHoldings();
  describePrice();
  describeAmounts();
  describeFeeRate();
  // The period is written from what it is, not read back off charts that have
  // just been replaced: reading them gave the whole range and the link lost
  // its period on every change of scale.
  writeUrl(current);
});
reflectScale();
applyLayout();

// ---- the chance of the day --------------------------------------------------

/** A cell with its column's name, read out once the table collapses into blocks. */
function numberCell(text, label) {
  const cell = document.createElement("td");
  cell.textContent = text;
  cell.setAttribute("data-label", label);
  return cell;
}

// Hidden where a pinned commit is older than the forecasts, like a chart whose
// data is not there.
document.getElementById("panel-forecast").hidden = published.forecast === null;
if (published.forecast !== null) {
  const score = scoreOf(published.forecast, published.forecast2);
  // Empty where a pinned commit has the first rule and not the second.
  const second = [...(published.forecast2 ?? []), ...(running.forecast2 ? [running.forecast2] : [])];
  say("forecast-chance", [
    describeForecast(published.forecast, running.forecast, longDay),
    describeSecond(published.forecast, running.forecast, second),
  ].filter(Boolean).join(" "));
  say("forecast-score", describeScore(score, longDay));
  say("forecast-decided",
    `Only two days decide. After ${longDay(DECIDED_AFTER.constant)} the first rule is compared with `
    + `the same chance every day. After ${longDay(DECIDED_AFTER.calendar)} it is compared with the `
    + "calendar, and the second rule with the first. Until then the score is only to look at.");
  document.getElementById("forecast-table").hidden = score.days === 0;
  document.getElementById("forecast-list").replaceChildren(...score.rules.map((rule) => {
    const row = document.createElement("tr");
    const name = document.createElement("td");
    name.textContent = rule.name;
    row.append(name, numberCell(rule.miss.toFixed(3), "miss"),
      numberCell(`${Math.round(100 * rule.right)}%`, "right"));
    return row;
  }));
}

// ---- which earlier windows looked like this one ----------------------------

// Ten rather than all of them. The sentence above the table already says how
// many reached the bar, and a reader given forty-six rows reads none of them.
const SHOWN_MATCHES = 10;
// A matched window is a handful of days, and a handful of days fills a chart
// with almost nothing. A month either side puts it back among its neighbours.
const CONTEXT_DAYS = 30;

const dayInput = document.getElementById("similar-day");
const lengthSelect = document.getElementById("similar-length");
const matchList = document.getElementById("similar-list");

dayInput.min = bounds.first;
// The charts reach the day in progress; this does not. A window is made of
// days that are over, so the newest one a reader may ask for is the newest one
// there is a whole day of.
dayInput.max = coverage.through;
for (const length of QUERY_LENGTHS) {
  const option = document.createElement("option");
  option.value = String(length);
  option.textContent = String(length);
  lengthSelect.append(option);
}

// Clamped to the data: a window near either end would otherwise ask for days
// that do not exist, and the period would come back as the whole range.
function contextFor(match) {
  const from = Math.max(at(match.from) - CONTEXT_DAYS * MS_PER_DAY, at(bounds.first));
  const to = Math.min(at(match.to) + CONTEXT_DAYS * MS_PER_DAY, at(bounds.last));
  return { from: asDay(from), to: asDay(to) };
}

function matchRow(match) {
  const row = document.createElement("tr");
  const range = contextFor(match);

  const when = document.createElement("td");
  const link = document.createElement("a");
  // A real href, so the match can be copied, opened in a tab or read as what
  // it is; the click is caught only to save reloading the page onto itself.
  link.href = `${location.pathname}${writeSearch(urlState(range))}`;
  link.textContent = `${match.from} to ${match.to}`;
  link.addEventListener("click", (event) => {
    event.preventDefault();
    applyRange(range);
    writeUrl(range);
  });
  when.append(link);

  row.append(when, numberCell(match.distance.toFixed(2), "distance"),
    numberCell(match.similarity.toFixed(3), "similarity"));
  return row;
}

function runSearch() {
  lengthSelect.value = String(query.length);
  const searched = queryWindow(published.price, query.day, query.length);
  if (!searched) {
    say("similar-sub",
      `The data has no ${query.length}-day window ending on ${query.day}.`);
    matchList.replaceChildren();
    return;
  }
  // The input shows the window actually searched, which is how a reader sees
  // which days "the most recent one" turned out to mean.
  dayInput.value = searched.to;

  const found = mostSimilar(published.price, searched.from, searched.to);
  const said = describeSearch(found, { from: searched.from, length: query.length });
  say("similar-sub", found.matches.length > SHOWN_MATCHES
    ? `${said} The ${SHOWN_MATCHES} nearest are listed.`
    : said);
  matchList.replaceChildren(...found.matches.slice(0, SHOWN_MATCHES).map(matchRow));
}

dayInput.addEventListener("change", () => {
  query.day = dayInput.value === "" ? null : dayInput.value;
  runSearch();
  writeUrl(current);
});
lengthSelect.addEventListener("change", () => {
  query.length = Number(lengthSelect.value);
  runSearch();
  writeUrl(current);
});
document.getElementById("similar-latest").addEventListener("click", () => {
  query.day = null;
  runSearch();
  writeUrl(current);
});
runSearch();

// A drag fires continuously. The stack is rebuilt and the address bar written
// for the range it lands on; doing either on every frame is work nobody sees.
//
// `ours` says who moved the window. A period the page set itself is already in
// the address bar and must not be written again, but a reader who takes hold
// of the zoom during that wait outranks it -- the flag belongs to the wait,
// not to the page, or a drag that lands within 150 ms of a preset goes
// unwritten.
function settle(ours = false) {
  if (!ours) programmatic = false;
  clearTimeout(pending);
  pending = setTimeout(() => {
    current = currentRange();
    reflect(current);
    rebuildBands();
    describeFeeRate();
    if (!programmatic) writeUrl(current);
    programmatic = false;
  }, 150);
}

// A link that names neither end gets the default period rather than the whole
// history. Nothing is written back to the address bar for it: applyRange marks
// the move as the page's own, so a bare link stays bare and keeps meaning "the
// last thirty days" however long from now it is opened.
applyRange(asked.state.from === null && asked.state.to === null
  ? rangeFor(DEFAULT_PERIOD, bounds)
  : { from: asked.state.from, to: asked.state.to });

// A copied link is pinned to the data it was copied from, so it shows the
// same numbers next year as it does today. That is the point of the link: a
// figure in an article is checkable only against the data it was written from.
//
// Deliberately not location.href: the address bar is the live view and stays
// that way. Pinning it would raise the banner on a page the reader never asked
// to pin.
installCopyLink(document.getElementById("copy"), {
  commit: asked.state.data,
  search: (commit) => writeSearch({ ...urlState(), data: commit }),
});

// The tokens changed and ECharts holds resolved colours, so the options are
// rebuilt rather than the charts merely redrawn.
installTheme(document.getElementById("theme"), () => redraw(charts));

let wasNarrow = view.width < 640;
new ResizeObserver(() => {
  view.width = innerWidth;
  const narrow = view.width < 640;
  // Crossing 640px wraps the legend onto several rows, which changes the grid
  // rather than the canvas: resize() alone would leave it over the plot.
  if (narrow !== wasNarrow) redraw(charts);
  for (const entry of charts) entry.chart.resize();
  wasNarrow = narrow;
}).observe(document.querySelector(".page"));
