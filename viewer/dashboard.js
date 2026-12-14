// The dashboard: three charts on one time axis, drawn from the published
// datasets every time the page is opened.
//
// Nothing here is stored or precomputed. The page fetches the three files,
// drops the day still being filled, and draws what is left.

import { bandShares, bucketCounts, pickDetail, pointsFor } from "./buckets.js";
import { loadPublished } from "./data.js";
import { PRESET_NAMES, presetFor, rangeFor } from "./periods.js";
import { readState, writeSearch } from "./url-state.js";

const MS_PER_DAY = 86400000;
const GROUP = "btc";

const probe = document.createElement("span");
probe.style.display = "none";
document.body.appendChild(probe);

// ECharts cannot read a CSS variable, and light-dark() resolves only against a
// real element, so the tokens are read off a hidden probe at render time.
function token(name) {
  probe.style.color = `var(${name})`;
  return getComputedStyle(probe).color;
}

const channels = (colour) => (colour.match(/\d+(\.\d+)?/g) || []).slice(0, 3).map(Number);

function ramp(count) {
  const lo = channels(token("--ramp-lo"));
  const hi = channels(token("--ramp-hi"));
  return Array.from({ length: count }, (unused, index) => {
    const t = count === 1 ? 0 : index / (count - 1);
    return `rgb(${lo.map((c, i) => Math.round(c + (hi[i] - c) * t)).join(",")})`;
  });
}

const at = (date) => new Date(`${date}T00:00:00Z`).getTime();
const grouped = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const money = (value) => `$${grouped.format(value)}`;
const longDay = (date) => new Date(at(date)).toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

function compact(value) {
  if (value >= 1e9) return `${+(value / 1e9).toFixed(1)}B`;
  if (value >= 1e6) return `${+(value / 1e6).toFixed(1)}M`;
  if (value >= 1e3) return `${+(value / 1e3).toFixed(1)}k`;
  return String(+value.toFixed(2));
}

const say = (id, text) => { document.getElementById(id).textContent = text; };

// ---- chart options ---------------------------------------------------------

function common(view) {
  return {
    animation: false,
    textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
    tooltip: {
      trigger: "axis", axisPointer: { type: "line" },
      backgroundColor: token("--panel"), borderColor: token("--line"),
      textStyle: { color: token("--ink") },
    },
    axisPointer: { link: [{ xAxisIndex: "all" }] },
    xAxis: {
      type: "time", min: view.from, max: view.to, splitLine: { show: false },
      axisLine: { lineStyle: { color: token("--line") } },
      axisLabel: { color: token("--muted"), fontSize: 12, hideOverlap: true },
    },
  };
}

function lineChart({ data, colour, format, view }) {
  return {
    ...common(view),
    grid: { left: 64, right: 16, top: 12, bottom: 28 },
    yAxis: {
      type: "log",
      axisLabel: { color: token("--muted"), fontSize: 12, formatter: format },
      splitLine: { lineStyle: { color: token("--line") } },
    },
    // 'filter' drops the points outside the window, which is what lets the log
    // axis rescale to the period on screen instead of staying squashed.
    dataZoom: [{ type: "inside", xAxisIndex: 0, filterMode: "filter" }],
    series: [{
      type: "line", data, symbol: "none",
      lineStyle: { width: 1.5, color: colour }, itemStyle: { color: colour },
    }],
  };
}

function bandsChart({ labels, buckets, view }) {
  const colours = ramp(labels.length);
  const shares = bandShares(buckets);
  const narrow = view.width < 640;
  return {
    ...common(view),
    grid: { left: 64, right: 16, top: narrow ? 108 : 44, bottom: 28 },
    legend: {
      top: 0, type: "scroll", data: labels,
      textStyle: { color: token("--muted"), fontSize: 12 },
      inactiveColor: token("--line"),
    },
    yAxis: {
      type: "value", min: 0, max: 100,
      axisLabel: { color: token("--muted"), fontSize: 12, formatter: "{value}%" },
      splitLine: { lineStyle: { color: token("--line") } },
    },
    // 'none' on a stack: filtering would cut the areas at the window edge.
    // Holding fewer points is what keeps this chart quick, not filtering.
    dataZoom: [{ type: "inside", xAxisIndex: 0, filterMode: "none" }],
    // No sampling: LTTB picks different days per series and the stacks stop
    // lining up, opening white holes in the area.
    series: labels.map((label, index) => ({
      name: label, type: "line", stack: "bands", symbol: "none",
      lineStyle: { width: 0 }, emphasis: { disabled: true },
      areaStyle: { color: colours[index] }, itemStyle: { color: colours[index] },
      data: buckets.map((bucket, row) => [at(bucket.date), shares[row][index]]),
    })),
  };
}

// ---- the page --------------------------------------------------------------

const published = await loadPublished();
const { coverage } = published;

const view = {
  from: at(published.bands.rows[0].date),
  to: at(coverage.through),
  width: innerWidth,
};
const spanDays = (view.to - view.from) / MS_PER_DAY;

const lastPrice = published.price.at(-1);
const lastBands = published.bands.rows.at(-1);
const lastAmount = published.amounts.at(-1);
const transactions = lastBands.counts.reduce((sum, count) => sum + count, 0);

say("fig-price", money(lastPrice.close));
say("fig-price-under", `close on ${longDay(lastPrice.date)}`);
say("fig-transactions", grouped.format(transactions));
say("fig-transactions-under", `main-chain transactions on ${longDay(lastBands.date)}`);
say("fig-amount", `${compact(lastAmount.amount)} BTC`);
say("fig-amount-under", `in transaction outputs on ${longDay(lastAmount.date)}`);

// 1.8 asked for this: a stale site is indistinguishable from a healthy one
// unless the page says which day it is actually showing.
say("through", coverage.through);
say("coverage",
  `price ${grouped.format(coverage.price.days)} days from ${coverage.price.first}; ` +
  `on-chain ${grouped.format(coverage.bands.days)} days from ${coverage.bands.first}`);
if (coverage.issues.length > 0) {
  const problem = document.getElementById("problem");
  problem.hidden = false;
  problem.textContent = coverage.issues.join(" ");
}

const charts = [];
function mount(id, build) {
  const chart = echarts.init(document.getElementById(id));
  chart.setOption(build());
  chart.group = GROUP;
  charts.push({ chart, build });
  return chart;
}

mount("plot-price", () => lineChart({
  data: published.price.map((row) => [at(row.date), row.close]),
  colour: token("--accent"),
  format: (value) => `$${compact(value)}`,
  view,
}));

mount("plot-amounts", () => lineChart({
  data: published.amounts.filter((row) => row.amount > 0)
    .map((row) => [at(row.date), row.amount]),
  colour: token("--ink"),
  format: compact,
  view,
}));

const bounds = { first: published.bands.rows[0].date, last: coverage.through };
const asked = readState(location.search);
if (asked.issues.length > 0) {
  const problem = document.getElementById("problem");
  problem.hidden = false;
  problem.textContent = `This link was not fully understood: ${asked.issues.join("; ")}.`;
}

let detail = pickDetail(spanDays);
const bands = mount("plot-bands", () => bandsChart({
  labels: published.bands.labels,
  buckets: bucketCounts(published.bands.rows, detail),
  view,
}));

echarts.connect(GROUP);

function describeBands() {
  const buckets = bucketCounts(published.bands.rows, detail);
  const per = { day: "day", week: "week", month: "month" }[detail];
  say("bands-sub",
    `Share of main-chain transactions per UTC ${per}, in order from ` +
    `${published.bands.labels[0]} to ${published.bands.labels.at(-1)}. ` +
    `${grouped.format(pointsFor(buckets, published.bands.labels.length))} points.`);
}
describeBands();

// The stack is redrawn at the detail the window deserves. Spike 1.3: its cost
// follows the points it holds, so zooming in has to hand it fewer, not filter
// what it already has.
let adjusting = false;
bands.on("dataZoom", () => {
  if (adjusting) return;
  const visible = windowMs();
  const wanted = pickDetail((visible.to - visible.from) / MS_PER_DAY);
  if (wanted === detail) return;
  detail = wanted;
  adjusting = true;
  bands.setOption({
    series: bandsChart({
      labels: published.bands.labels,
      buckets: bucketCounts(published.bands.rows, detail),
      view,
    }).series,
  });
  adjusting = false;
  describeBands();
});

// ---- the period, which lives in the URL ------------------------------------

const asDay = (ms) => new Date(ms).toISOString().slice(0, 10);

// The axis is pinned to the whole range on every chart, so the window is read
// back as a fraction of it. Percentages are always present; startValue and
// endValue are not set by every kind of zoom, and reading them would leave the
// bands at the wrong level of detail after a drag.
function windowMs() {
  const [zoom] = bands.getOption().dataZoom;
  const whole = view.to - view.from;
  return {
    from: view.from + (whole * (zoom.start ?? 0)) / 100,
    to: view.from + (whole * (zoom.end ?? 100)) / 100,
  };
}

function currentRange() {
  const visible = windowMs();
  const range = { from: asDay(visible.from), to: asDay(visible.to) };
  // The whole range is written as nothing, so the default view has a clean URL
  // and two links to the same view are the same string.
  return range.from <= bounds.first && range.to >= bounds.last
    ? { from: null, to: null }
    : range;
}

let applying = false;

function applyRange(range) {
  applying = true;
  bands.dispatchAction({
    type: "dataZoom",
    startValue: range.from ? at(range.from) : view.from,
    endValue: range.to ? at(range.to) : view.to,
  });
  applying = false;
  reflect(range);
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

// replaceState, not pushState: dragging a zoom would otherwise fill the back
// button with every intermediate range the drag passed through.
function writeUrl(range) {
  const search = writeSearch({ ...asked.state, from: range.from, to: range.to });
  history.replaceState(null, "", search === "" ? location.pathname : search);
}

let pending = 0;
function urlFollowsZoom() {
  if (applying) return;
  clearTimeout(pending);
  // A drag fires continuously. The address bar only needs the range it lands
  // on, and rewriting it on every frame is work nobody sees.
  pending = setTimeout(() => {
    const range = currentRange();
    reflect(range);
    writeUrl(range);
  }, 200);
}
for (const entry of charts) entry.chart.on("dataZoom", urlFollowsZoom);

applyRange({ from: asked.state.from, to: asked.state.to });

const copyButton = document.getElementById("copy");
copyButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(location.href);
    copyButton.textContent = "Copied";
  } catch {
    // Clipboard access can be refused, and silently doing nothing would look
    // like a broken button.
    copyButton.textContent = "Copy failed";
  }
  setTimeout(() => { copyButton.textContent = "Copy link"; }, 1500);
});

const themeButton = document.getElementById("theme");
themeButton.addEventListener("click", () => {
  const dark = document.documentElement.dataset.theme !== "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  themeButton.textContent = dark ? "Light" : "Dark";
  themeButton.setAttribute("aria-pressed", String(dark));
  // The tokens changed and ECharts holds resolved colours, so the options are
  // rebuilt rather than the charts merely redrawn.
  for (const entry of charts) entry.chart.setOption(entry.build(), true);
});

let wasNarrow = view.width < 640;
new ResizeObserver(() => {
  view.width = innerWidth;
  const narrow = view.width < 640;
  for (const entry of charts) {
    // Crossing 640px wraps the legend onto several rows, which changes the grid
    // rather than the canvas: resize() alone would leave it over the plot.
    if (narrow !== wasNarrow) entry.chart.setOption(entry.build(), true);
    entry.chart.resize();
  }
  wasNarrow = narrow;
}).observe(document.querySelector(".page"));
