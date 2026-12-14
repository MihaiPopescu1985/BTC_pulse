// The dashboard: three charts on one time axis, drawn from the published
// datasets every time the page is opened.
//
// Nothing here is stored or precomputed. The page fetches the three files,
// drops the day still being filled, and draws what is left.

import { bandShares, bucketCounts, pickDetail, pointsFor } from "./buckets.js";
import { loadPublished } from "./data.js";
import { PRESET_NAMES, presetFor, rangeFor } from "./periods.js";
import { DEFAULT_CHARTS, readState, writeSearch } from "./url-state.js";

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

function lineChart({ data, colour, format, view, scale, unit }) {
  return {
    ...common(view),
    tooltip: {
      ...common(view).tooltip,
      valueFormatter: (value) => unit(value),
    },
    grid: { left: 64, right: 16, top: 12, bottom: 28 },
    yAxis: {
      // A log axis cannot show a zero, so a linear one is offered for the days
      // a reader wants differences rather than ratios.
      type: scale === "linear" ? "value" : "log",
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

function bandsChart({ labels, buckets, view, per }) {
  const colours = ramp(labels.length);
  const shares = bandShares(buckets);
  const narrow = view.width < 640;
  const counts = new Map(buckets.map((bucket, row) => [at(bucket.date), { bucket, shares: shares[row] }]));
  return {
    ...common(view),
    tooltip: {
      ...common(view).tooltip,
      // A bare 0.0559 in a tooltip reads as a count of transactions, which is
      // what it is a share of. Both numbers, and the period they cover, are
      // the only way the figure cannot be misread.
      formatter: (params) => {
        const found = counts.get(params[0].axisValue);
        if (!found) return "";
        const head = `${found.bucket.date}${found.bucket.days > 1 ? ` + ${found.bucket.days - 1} days` : ""}`;
        const rows = labels.map((label, index) =>
          `${label}: <strong>${found.shares[index].toFixed(1)}%</strong>` +
          ` (${grouped.format(found.bucket.counts[index])})`).reverse();
        return [head, ...rows].join("<br>");
      },
    },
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

// Read before loading: the link decides which copy of the datasets is read.
const asked = readState(location.search, { known: DEFAULT_CHARTS });
if (asked.issues.length > 0) {
  const note = document.getElementById("problem");
  note.hidden = false;
  note.textContent = `This link was not fully understood: ${asked.issues.join("; ")}.`;
}

const published = await loadPublished({ commit: asked.state.data });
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

const bounds = { first: published.bands.rows[0].date, last: coverage.through };

// Say it plainly: a reader who follows a link into frozen data and is not told
// will read it as today's. The way back out is a link, not an instruction.
if (published.source.commit) {
  const banner = document.getElementById("pinned");
  banner.hidden = false;
  const live = new URL(location.href);
  live.searchParams.delete("data");
  banner.innerHTML = "";
  banner.append(
    `This page is pinned to the data as it stood at commit ${published.source.commit}, `
    + `which ends on ${coverage.through}. Served by ${published.source.host}. `,
  );
  const link = document.createElement("a");
  link.href = `${live.pathname}${live.search}`;
  link.textContent = "See it with the current data";
  banner.append(link);
  banner.append(".");
}

let detail = pickDetail(spanDays);
let scale = asked.state.scale;
// The window the page is showing. Everything that draws reads it, so it is
// declared before anything that draws.
let current = { from: asked.state.from, to: asked.state.to };
// Declared here rather than beside settle(): applyLayout() runs before that
// point and would reach it in its temporal dead zone.
let pending = 0;

// One entry per chart the URL can name. The id is the id in the link, so the
// two cannot drift apart.
const BUILDERS = {
  price: () => lineChart({
    data: published.price.map((row) => [at(row.date), row.close]),
    colour: token("--accent"),
    format: (value) => `$${compact(value)}`,
    unit: (value) => `$${grouped.format(value)}`,
    view, scale,
  }),
  amounts: () => lineChart({
    // A log axis has no room for a zero, so a day with no outputs is dropped
    // rather than drawn at minus infinity. On a linear axis it belongs.
    data: published.amounts.filter((row) => scale === "linear" || row.amount > 0)
      .map((row) => [at(row.date), row.amount]),
    colour: token("--ink"),
    format: compact,
    unit: (value) => `${compact(value)} BTC`,
    view, scale,
  }),
  bands: () => bandsChart({
    labels: published.bands.labels,
    buckets: windowBuckets(),
    view,
    per: detail,
  }),
};

// The stack holds the window, not the history. Bucketing alone is not enough:
// at day detail every one of the 6,548 days would be in the series again, and
// spike 1.3 measured that at 193 ms a zoom step. filterMode is 'none' on a
// stack, so the slicing has to happen here.
function windowBuckets() {
  const from = current.from ? at(current.from) : view.from;
  const to = current.to ? at(current.to) : view.to;
  // A margin either side, so the areas reach the edges instead of stopping
  // short of them.
  const margin = 35 * MS_PER_DAY;
  const rows = published.bands.rows.filter((row) => {
    const when = at(row.date);
    return when >= from - margin && when <= to + margin;
  });
  return bucketCounts(rows, detail);
}

const charts = [];
const panels = new Map();
for (const id of DEFAULT_CHARTS) {
  const build = BUILDERS[id];
  const chart = echarts.init(document.getElementById(`plot-${id}`));
  chart.setOption(build());
  chart.group = GROUP;
  const entry = { id, chart, build, panel: document.getElementById(`panel-${id}`) };
  charts.push(entry);
  panels.set(id, entry);
}
const bands = panels.get("bands").chart;

echarts.connect(GROUP);

function describeBands() {
  const buckets = windowBuckets();
  const per = { day: "day", week: "week", month: "month" }[detail];
  say("bands-sub",
    `Share of main-chain transactions per UTC ${per}, in order from ` +
    `${published.bands.labels[0]} to ${published.bands.labels.at(-1)}. ` +
    `${grouped.format(pointsFor(buckets, published.bands.labels.length))} points.`);
}
describeBands();

// The stack is rebuilt for the window the reader is looking at: a new level of
// detail when the span crosses a threshold, and new data whenever the window
// moves, because what it holds is what it costs.
function rebuildBands() {
  detail = pickDetail((at(current.to ?? bounds.last) - at(current.from ?? bounds.first)) / MS_PER_DAY);
  bands.setOption({ series: BUILDERS.bands().series });
  describeBands();
}

// ---- the period, which lives in the URL ------------------------------------

const asDay = (ms) => new Date(ms).toISOString().slice(0, 10);

// The axis is pinned to the whole range on every chart, so the window is read
// back as a fraction of it. Percentages are always present; startValue and
// endValue are not set by every kind of zoom, and reading them would leave the
// bands at the wrong level of detail after a drag.
function shownEntries() {
  return shown.map((id) => panels.get(id));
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

function currentRange() {
  const visible = windowMs();
  const range = { from: asDay(visible.from), to: asDay(visible.to) };
  // The whole range is written as nothing, so the default view has a clean URL
  // and two links to the same view are the same string.
  return range.from <= bounds.first && range.to >= bounds.last
    ? { from: null, to: null }
    : range;
}

let programmatic = false;

// Dispatched to each visible chart rather than left to echarts.connect. A
// chart whose panel is hidden has no size, and propagation through the group
// stopped there: with price switched off, a link's period reached the bands
// and never reached the amounts.
function applyRange(range) {
  programmatic = true;
  current = { from: range.from ?? null, to: range.to ?? null };
  for (const entry of shownEntries()) {
    entry.chart.dispatchAction({
      type: "dataZoom",
      startValue: range.from ? at(range.from) : view.from,
      endValue: range.to ? at(range.to) : view.to,
    });
  }
  reflect(current);
  settle();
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

let shown = [...asked.state.charts];

// replaceState, not pushState: dragging a zoom would otherwise fill the back
// button with every intermediate range the drag passed through.
function writeUrl(range = currentRange()) {
  // The pin travels with the link: a snapshot that silently unpinned itself
  // when the reader moved the zoom would be worse than no snapshot.
  const search = writeSearch({
    from: range.from, to: range.to, charts: shown, scale, data: asked.state.data,
  });
  history.replaceState(null, "", search === "" ? location.pathname : search);
}

// ---- which charts, in which order ------------------------------------------

const stack = document.getElementById("panels");

function applyLayout() {
  for (const id of shown) {
    const entry = panels.get(id);
    entry.panel.hidden = false;
    // Appending an element that is already in the parent moves it, so putting
    // them back in order is the whole reordering.
    stack.append(entry.panel);
    entry.chart.group = GROUP;
    entry.chart.resize();
  }
  for (const entry of charts) {
    if (shown.includes(entry.id)) continue;
    entry.panel.hidden = true;
    // Out of the group while hidden, so a zero-sized chart is never in the way
    // of an action meant for the others.
    entry.chart.group = "";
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

const LABELS = { price: "Price", amounts: "Amounts", bands: "Bands" };
const chartButtons = new Map();
const chartControls = document.getElementById("charts");
for (const id of DEFAULT_CHARTS) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = LABELS[id];
  button.addEventListener("click", () => {
    shown = shown.includes(id)
      ? shown.filter((name) => name !== id)
      // Put it back where it belongs rather than at the end, so toggling a
      // chart off and on again does not quietly reorder the page.
      : DEFAULT_CHARTS.filter((name) => shown.includes(name) || name === id);
    applyLayout();
    writeUrl();
  });
  chartControls.append(button);
  chartButtons.set(id, button);
}

const scaleButton = document.getElementById("scale");
function reflectScale() {
  scaleButton.textContent = scale === "log" ? "Log scale" : "Linear scale";
  scaleButton.setAttribute("aria-pressed", String(scale === "log"));
}
scaleButton.addEventListener("click", () => {
  scale = scale === "log" ? "linear" : "log";
  reflectScale();
  // Only the charts with a value axis care; the bands are percentages of a
  // whole and have nowhere to go but nought to a hundred.
  for (const entry of charts) {
    if (entry.id !== "bands") entry.chart.setOption(entry.build(), true);
  }
  writeUrl();
});
reflectScale();
applyLayout();

// A drag fires continuously. The stack is rebuilt and the address bar written
// for the range it lands on; doing either on every frame is work nobody sees.
function settle() {
  clearTimeout(pending);
  pending = setTimeout(() => {
    current = currentRange();
    reflect(current);
    rebuildBands();
    if (!programmatic) writeUrl(current);
    programmatic = false;
  }, 150);
}
for (const entry of charts) entry.chart.on("dataZoom", settle);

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
