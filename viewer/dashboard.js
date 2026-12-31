// The dashboard: where the price stands today, how far it may travel, and which
// earlier weeks looked like this one.
//
// Nothing here is stored or precomputed. The page fetches the files, sets the
// day still being filled apart, and draws what is left. Every other series is
// in the explorer.

import { loadPublished, timeSince, timeSinceBrief } from "./data.js";
import { DECIDED_AFTER, describeForecast, describeScore, describeSecond, scoreOf } from "./forecast.js";
import { explorerLink, movedCharts } from "./moved.js";
import { DEFAULT_PERIOD, PRESET_NAMES, presetFor, rangeFor } from "./periods.js";
import { at, candleChart, compact, grouped } from "./plots.js";
import { installCopyLink, showPinned } from "./pin.js";
import { describeSearch, mostSimilar, queryWindow } from "./similar.js";
import { installTheme } from "./theme.js";
import {
  CHARTS, DEFAULT_CHARTS, EXPLORER, EXPLORER_DEFAULTS, QUERY_LENGTHS, readState, writeSearch,
} from "./url-state.js";

const MS_PER_DAY = 86400000;

// The pair the price dataset is built from is BTCUSDT, so the quote is the
// token. It sits after the figure rather than before it, the way the amount
// card beside it already reads.
const money = (value) => `${grouped.format(value)} USDT`;
const longDay = (date) => new Date(at(date)).toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

const say = (id, text) => { document.getElementById(id).textContent = text; };

// ---- the page --------------------------------------------------------------

// Several things may need saying about one link, and none may hide another.
const problems = [];
function report(what) {
  problems.push(what);
  const note = document.getElementById("problem");
  note.hidden = false;
  note.textContent = problems.join(" ");
}

// Read before loading: the link decides which copy of the datasets is read,
// and whether this is the page that draws what it asks for.
const asked = readState(location.search, { known: CHARTS });
const elsewhere = explorerLink(asked.state);
if (elsewhere !== null) {
  // Replaced, so the back button leads to where the reader came from.
  location.replace(elsewhere);
  // The page is on its way out. Nothing under this line has to run.
  await new Promise(() => {});
}
if (asked.issues.length > 0) {
  report(`This link was not fully understood: ${asked.issues.join("; ")}.`);
}
if (movedCharts(asked.state).length > 0) {
  report("This link also asks for charts that are in the explorer now.");
}

const published = await loadPublished({
  commit: asked.state.data, describing: true, also: ["forecast", "forecast2"],
});
const { coverage } = published;

// The day in progress, where there is one. Drawn on the chart and counted
// nowhere: `published.price` and the rest hold only days that are over, so the
// similarity search still compares five finished days with five finished days.
const { running } = published;
const runningDay = Object.values(running).some(Boolean)
  ? coverage.today
  : null;
// The chart reaches to the day being drawn, not to the last one that finished,
// or the point that says the page is alive would be outside the window.
const lastDrawn = runningDay ?? coverage.through;

const view = {
  from: at(published.price[0].date),
  // Half a day past the last midnight when that day is still running: a daily
  // point is drawn centred on its midnight, so the column the running day
  // occupies reaches half a day beyond it, and an axis that stops at the
  // midnight stops halfway through the thing the page is there to show.
  to: at(lastDrawn) + (runningDay ? MS_PER_DAY / 2 : 0),
};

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
if (coverage.issues.length > 0) report(coverage.issues.join(" "));

const bounds = { first: published.price[0].date, last: lastDrawn };

showPinned(document.getElementById("pinned"), published.source, coverage.through);

let scale = asked.state.scale;
// The window the page is showing. Everything that draws reads it, so it is
// declared before anything that draws.
let current = { from: asked.state.from, to: asked.state.to };
let pending = 0;

/** The finished days, and the one still running. */
const drawnDays = running.price ? [...published.price, running.price] : published.price;

// Candles rather than a line of closes: what the day did, not only where it
// ended. ECharts reads a candle as [open, close, low, high], in that order.
const build = () => candleChart({
  data: drawnDays.map((row) => [at(row.date), row.open, row.close, row.low, row.high]),
  unit: (value) => `${compact(value)} USDT`,
  view, scale, running: running.price ? at(running.price.date) : null,
});

const chart = echarts.init(document.getElementById("plot-price"));
chart.setOption(build());
// Wrapped, not passed: ECharts hands the handler an event, and settle() reads
// its first argument as "the page did this".
chart.on("dataZoom", () => { if (!echoing) settle(); });

// Where the price comes from belongs on the panel showing it, not only in the
// catalogue. It is republished as somebody else served it, and the terms are
// theirs. The catalogue carries the full sentence and the Data link in the
// header reaches it; what the dashboard owes a reader is that there is a
// sentence to go and read, met where the number is met.
//
// The scale is here because a price read off a log axis and one read off a
// linear axis are not the same picture to anybody skimming.
function describePrice() {
  say("price-sub",
    `Daily open, high, low and close in USDT, UTC days, ${scale} scale. `
    + "From Binance (BTCUSDT), not this project's node, and on Binance's terms "
    + "rather than this project's. "
    + "A hollow candle is a day that closed above its open."
    + (running.price ? " The shaded day is still running." : ""));
}
describePrice();

// ---- the period, which lives in the URL ------------------------------------

const asDay = (ms) => new Date(ms).toISOString().slice(0, 10);

// The axis is pinned to the whole range, so the window is read back as a
// fraction of it. Percentages are always present; startValue and endValue are
// not set by every kind of zoom.
function windowMs() {
  const [zoom] = chart.getOption().dataZoom;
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

/** How far right a window ending on `day` reaches: its midnight, or the far
 * side of its column when the day is still being written. */
const edgeOf = (day) => at(day) + (day === runningDay ? MS_PER_DAY / 2 : 0);

function applyRange(range) {
  programmatic = true;
  // The chain is eight years older than the price, and links to its days are
  // still opened: they show the price from its first one.
  const from = range.from && range.from < bounds.first ? bounds.first : range.from;
  current = { from: from ?? null, to: range.to ?? null };
  echoing = true;
  chart.dispatchAction({
    type: "dataZoom",
    startValue: from ? at(from) : view.from,
    // The axis reaching past the running day does not help on its own: the
    // zoom is what the reader is looking through, and a zoom asked to end at
    // that day's midnight ends where its column begins.
    endValue: range.to ? edgeOf(range.to) : view.to,
  });
  echoing = false;
  reflect(current);
  settle(true);
}

// Replacing an option leaves the chart with no zoom on it: it is a new chart
// that happens to sit in the same box, and it shows all of history. So the
// window is given back in the same breath.
function redraw() {
  chart.setOption(build(), true);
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
    charts: DEFAULT_CHARTS, q: query.day, qlen: query.length,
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

const scaleButton = document.getElementById("scale");
function reflectScale() {
  scaleButton.textContent = scale === "log" ? "Log scale" : "Linear scale";
  scaleButton.setAttribute("aria-pressed", String(scale === "log"));
}
scaleButton.addEventListener("click", () => {
  scale = scale === "log" ? "linear" : "log";
  reflectScale();
  redraw();
  describePrice();
  // The period is written from what it is, not read back off a chart that has
  // just been replaced: reading it gave the whole range and the link lost
  // its period on every change of scale.
  writeUrl(current);
});
reflectScale();

// The explorer opens on the same data, so a pinned page does not lead out of it.
document.getElementById("explorer").href = `explore.html${writeSearch(
  { ...EXPLORER_DEFAULTS, data: asked.state.data }, { shape: EXPLORER })}`;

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
// The chart reaches the day in progress; this does not. A window is made of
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

// A drag fires continuously. The address bar is written for the range it lands
// on; doing it on every frame is work nobody sees.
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
    if (!programmatic) writeUrl(current);
    programmatic = false;
  }, 150);
}

// A link that names neither end gets the default period rather than the whole
// history. Nothing is written back to the address bar for it: applyRange marks
// the move as the page's own, so a bare link stays bare and keeps meaning "the
// last thirty days" however long from now it is opened.
const beforePrice = asked.state.to !== null && asked.state.to < bounds.first;
if (beforePrice) {
  report(`The price starts on ${longDay(bounds.first)}. The explorer has the days before it.`);
}
applyRange(beforePrice || (asked.state.from === null && asked.state.to === null)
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

// The tokens changed and ECharts holds resolved colours, so the option is
// rebuilt rather than the chart merely redrawn.
installTheme(document.getElementById("theme"), redraw);

new ResizeObserver(() => chart.resize()).observe(document.querySelector(".page"));
