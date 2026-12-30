// The explorer: the published data and the indicators made from it, on one
// date axis.
//
// This page exists to put two series next to each other and see whether they
// move together. It used to hold five views, one per subject, and a view
// boundary is a boundary a chart cannot cross -- a price feature and an
// on-chain amount were never in the same payload, so they could not be drawn
// against each other. There is one table now, and what the views were are
// named selections over it: a reader picks one and then adds whatever else
// they came for.
//
// It reads the datasets through the same loader as the dashboard, so it
// inherits the host fallback, the pinned commit and the part-day treatment
// rather than arranging its own.

import {
  axesFor,
  CANDLESTICK_LABEL,
  daysIn,
  NARROW,
  hasCandlestick,
  overlayOption,
  pulseTheme,
  singleSeriesOption,
  unitsFor,
  windowFor,
} from "./charts.js";
import { DataError, loadPublished } from "./data.js";
import { installCopyLink, showPinned } from "./pin.js";
import { grouped } from "./plots.js";
import { SELECTIONS, selectionFor, tableFrom } from "./features/table.js";
import { againstYear } from "./features/past.js";
import { QUESTIONS, questionOf } from "./features/questions.js";
import { isRetired, retiredSays } from "./features/retired.js";
import { detectSwings } from "./features/swings.js";
import { unitsClause } from "./features/units.js";
import { installTheme } from "./theme.js";
import { EXPLORER, readState, writeSearch } from "./url-state.js";

const THEME = "pulse";

// Read before anything is loaded: the link decides which copy of the datasets
// is read, as well as what is drawn from it.
const asked = readState(location.search, { shape: EXPLORER });

// The candlestick is not a series in the table -- it is four of them drawn as
// one -- and its label has spaces and brackets in it. In a link it is what the
// selection that draws it is called.
const URL_CANDLES = "candles";
const toUrlName = (name) => (name === CANDLESTICK_LABEL ? URL_CANDLES : name);
const fromUrlName = (name) => (name === URL_CANDLES ? CANDLESTICK_LABEL : name);

const state = {
  table: null,
  swings: null,
  // Where the table came from, for the line under the picker.
  source: "",
  picked: new Set(),
  layout: asked.state.layout,
  // What the reader would like the value axes to be. Whether a chart can
  // honour it is the chart's own question: most of this table touches zero.
  scale: asked.state.scale,
  swings_on: asked.state.swings,
  pivots: asked.state.pivots,
  past: asked.state.past,
  charts: [],
  // The period, as days or null for "wherever the picked series are". Null is
  // not written to the link, so a bare link stays bare and keeps meaning "open
  // on the data" however much data there is by then.
  from: asked.state.from,
  to: asked.state.to,
};

const el = {};
const IDS = [
  "theme", "problem", "pinned", "selections", "layout", "swings", "pivots",
  "filter", "series", "select-all", "select-visible", "select-none",
  "picker-sub", "panels", "picked-count", "copy", "scale", "past",
];

function grab() {
  for (const id of IDS) el[id] = document.getElementById(id);
}

function say(what) {
  el.problem.textContent = what;
  el.problem.hidden = what === "";
}

// --------------------------------------------------------------------- link

/** What is drawn, in the table's order rather than the order it was clicked. */
function drawn() {
  return pickable().filter((name) => state.picked.has(name));
}

/**
 * Everything the URL holds, in one place. Three things write a link -- the
 * address bar, the Copy button and the way back out of a pinned page -- and a
 * key one of them forgot would silently drop out of that link alone.
 */
function urlState(commit = asked.state.data) {
  return {
    from: state.from,
    to: state.to,
    // Before the table arrives there is nothing to filter, and what the link
    // asked for is still the best answer to what this page is showing.
    series: state.table === null ? asked.state.series : drawn().map(toUrlName),
    layout: state.layout,
    swings: state.swings_on,
    pivots: state.pivots,
    past: state.past,
    scale: state.scale,
    data: commit,
  };
}

// replaceState, not pushState: dragging a zoom would otherwise fill the back
// button with every intermediate window the drag passed through.
function writeUrl() {
  const search = writeSearch(urlState(), { shape: EXPLORER });
  history.replaceState(null, "", search === "" ? location.pathname : search);
}

let pending = 0;

/**
 * The window a reader left the zoom at, written down once they stop moving it.
 *
 * A drag fires continuously, and the charts already show what they show: the
 * address bar is the only thing that has to catch up, so nothing is redrawn
 * here. The period is read off the first chart because they are connected and
 * all show the same one.
 */
function settle() {
  clearTimeout(pending);
  pending = setTimeout(() => {
    if (state.charts.length === 0 || state.table === null) return;
    const [zoom] = state.charts[0].getOption().dataZoom;
    const period = daysIn(state.table, zoom);
    state.from = period.from;
    state.to = period.to;
    writeUrl();
  }, 150);
}

// ------------------------------------------------------------------- picking

/**
 * Every name a reader can pick, the candlestick included where it is real.
 *
 * A retired series is here only while it is picked, which a link can do: a
 * reader has to see it in the list to take it off the chart.
 */
function pickable() {
  if (state.table === null) return [];
  const names = Object.keys(state.table.series)
    .filter((name) => !isRetired(name) || state.picked.has(name));
  return hasCandlestick(state.table) ? [CANDLESTICK_LABEL, ...names] : names;
}

/** Which group a name belongs to, for the label beside it in the list. */
function groupOf(name) {
  if (name === CANDLESTICK_LABEL) return "price";
  const found = state.table.groups.find((group) => group.series.includes(name));
  return found ? found.name : "";
}

function listed() {
  const needle = el.filter.value.trim().toLowerCase();
  // The questions too: a reader who types "fall" knows what they want to ask
  // and not what the series is called.
  return pickable().filter((name) => !needle
    || `${name} ${questionOf(name)}`.toLowerCase().includes(needle));
}

function syncList() {
  const names = listed();
  el.series.replaceChildren(...names.map((name) => {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = `${name}  ·  ${questionOf(name) || groupOf(name)}`;
    option.selected = state.picked.has(name);
    return option;
  }));
  syncCount(names.length);
}

/** How much of the table is picked, and how much of it the filter is showing. */
function syncCount(listedCount = listed().length) {
  // This line is the summary of a panel that folds, so it has to make sense
  // with the panel shut, where the filter and the list are both out of sight.
  // How many are listed is only worth saying while the filter is hiding some.
  const all = pickable().length;
  const narrowed = listedCount < all ? `, ${listedCount} of them listed` : "";
  el["picked-count"].textContent = `${state.picked.size} of ${all} picked${narrowed}`;
}

function readList() {
  // Only the names on show are up for change: one filtered out of the list
  // stays picked rather than being dropped by a search a reader forgot about.
  for (const option of el.series.children) {
    if (option.selected) state.picked.add(option.value);
    else state.picked.delete(option.value);
  }
  // The list is not rebuilt here: a reader is in the middle of using it, and
  // replacing the options under them loses the scroll position and the
  // keyboard's place in it. Only the count has to catch up.
  syncCount();
}

// ------------------------------------------------------------------- drawing

function clearCharts() {
  for (const chart of state.charts) chart.dispose();
  state.charts = [];
  echarts.disconnect(THEME);
  el.panels.replaceChildren();
}

/**
 * One chart in a panel of its own, in the vocabulary the dashboard uses: a
 * heading, a sentence saying what is drawn, and the plot under them.
 *
 * `asks` are lines between the two, for a chart of several series that each
 * answer a question: one heading cannot ask them all.
 */
function panel(heading, about, label, asks = []) {
  const section = document.createElement("section");
  section.className = "panel";
  const title = document.createElement("h2");
  title.textContent = heading;
  const sub = document.createElement("div");
  sub.className = "sub";
  sub.textContent = about;
  const plot = document.createElement("div");
  plot.className = "plot";
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", label);
  section.append(title);
  if (asks.length > 0) {
    const list = document.createElement("ul");
    list.className = "asks";
    list.append(...asks.map((line) => {
      const item = document.createElement("li");
      item.textContent = line;
      return item;
    }));
    section.append(list);
  }
  section.append(sub, plot);
  el.panels.appendChild(section);
  return plot;
}

function draw(targets) {
  // Registered before every draw: the tokens answer differently in light and
  // in dark, and a chart keeps the colours it was built with.
  echarts.registerTheme(THEME, pulseTheme());
  for (const target of targets) {
    const chart = echarts.init(target.element, THEME, { renderer: "canvas" });
    chart.group = THEME;
    chart.setOption(target.option, true);
    // The window is set in the option rather than dispatched, so building a
    // chart raises no zoom event and a link that named no period stays bare.
    // Every event that arrives here is therefore a reader's own.
    chart.on("dataZoom", settle);
    state.charts.push(chart);
  }
  if (state.charts.length > 1) echarts.connect(THEME);
}

const isNarrow = () => (globalThis.innerWidth ?? NARROW * 2) < NARROW;

const andList = (names) => (names.length <= 3
  ? names.join(", ")
  : `${names.slice(0, 3).join(", ")} and ${names.length - 3} more`);

/**
 * Which scale a chart of these series came to, for the sentence under its
 * heading.
 *
 * The scale is a preference here rather than an instruction, so the subtitle
 * has to say what happened to it: a reader looking at a linear axis they did
 * not ask for is owed the name of the series that could not be drawn on a log
 * one. Worked out from the same function the chart is built with, or the
 * sentence and the chart could disagree.
 */
function scaleSays(names, table) {
  const axes = axesFor(names, table, state.scale);
  const side = (axis) => (axis.scale === "log" ? "log scale" : "linear scale");
  const because = (axis) => {
    if (axis.gaps.length > 0) return `, with a gap on days at zero for ${andList(axis.gaps)}`;
    if (axis.blocked.length > 0) return `, ${andList(axis.blocked)} reaching zero or below`;
    // The log button is on and nothing in the numbers stopped it.
    return state.scale === "log" && !state.past && axis.scale === "linear"
      ? ", as shares always are" : "";
  };
  if (axes.right) {
    return `${side(axes.left)} on the left and ${side(axes.right)} on the right`
      + `${because(axes.right)}${because(axes.left)}.`;
  }
  return `${side(axes.left)}${because(axes.left)}.`;
}

/**
 * What these series are in, for the sentence under the heading.
 *
 * It comes before the scale because the scale is a property of the drawing and
 * the unit is a property of the number: a reader wants to know what they are
 * looking at before how it has been stretched.
 */
function unitsSay(names, table) {
  const clause = unitsClause(names, unitsFor(table));
  return clause === "" ? "" : `${clause}, `;
}

/**
 * What the chart could not do about those units, when there were too many.
 *
 * A chart has two sides, so two units can each have a scale of their own and
 * three cannot. Rather than refuse, the chart draws them together and this
 * says so, and names the one control that does what the axis cannot. Said
 * only when it is true: on one or two units the chart has already separated
 * them and there is nothing to warn about.
 *
 * Overlaid only, which needs no guard here: a stacked chart is one series per
 * panel and builds its sentence without this.
 */
function crowdingSays(names, table) {
  const { units } = axesFor(names, table, state.scale);
  return units > 2
    ? ` These ${units} units share one axis, which cannot hold them apart:`
      + " Stack draws each series on its own."
    : "";
}

/**
 * The name of a series whose heading is its question, and how to read it.
 *
 * How to read it is about the value itself, so against the past year only the
 * name is left.
 */
function named(name) {
  if (questionOf(name) === "") return "";
  return state.past ? `${name}. ` : `${name}. ${QUESTIONS[name].reads} `;
}

/** A sentence in place of a chart, or over the charts. */
function note(what) {
  const line = document.createElement("p");
  line.className = "note";
  line.textContent = what;
  el.panels.appendChild(line);
  return line;
}

/** What to say about series that have left the list, and where the why is. */
function noteRetired(names) {
  const says = retiredSays(names, (name) => name in state.table.series);
  if (says === "") return;
  const why = document.createElement("a");
  why.setAttribute("href", "../articles/do-indicators-repeat-each-other/");
  why.textContent = "Why they left";
  note(`${says} `).append(why);
}

function render() {
  clearCharts();
  if (state.table === null) return;

  // A share of a year has one scale and no candles, so what is about either
  // has nothing to do while it is on.
  el.scale.disabled = state.past;
  el.swings.disabled = state.past;
  el.pivots.disabled = state.past || !state.swings_on;

  const all = drawn();
  const picked = state.past ? all.filter((name) => name !== CANDLESTICK_LABEL) : all;
  if (picked.length < all.length) {
    note("The candles are four prices a day and cannot be compared with the past year. Pick close to compare the price.");
    if (picked.length === 0) return;
  }
  if (picked.length === 0) {
    note("Nothing picked yet. Choose a selection above, or pick series by hand.");
    return;
  }
  noteRetired(picked);
  const table = state.past ? againstYear(state.table, picked) : state.table;

  const swings = state.swings_on ? state.swings : null;
  // One window for all of them: stacked charts are zoom-linked, so starting
  // them at different places would have the first interaction jump them all
  // somewhere none of them began. The period if the link named one, and
  // otherwise wherever the picked series have days.
  const options = {
    swings,
    showPivots: state.pivots,
    scale: state.scale,
    // How much room a chart may spend on its margins is the page's business,
    // the page being the thing that knows how wide it is. The dashboard's
    // bands chart has asked the same question since it had a legend to wrap.
    narrow: isNarrow(),
    window: windowFor(table, picked, state),
  };
  // What the axis covers, which is the whole table, and not what the view
  // opens on, which is a period if a link named one and otherwise only where
  // the picked series have days. Saying the first without the second reads as
  // a mistake when the axis starts in 2018 and this sentence starts in 2009.
  const dates = table.dates;
  const last = dates[dates.length - 1];
  const opens = state.from === null && state.to === null
    ? "the view opens where the data does"
    : `this view is ${state.from ?? dates[0]} to ${state.to ?? last}`;
  const axis = `The axis runs ${dates[0]} to ${last}, ${
    grouped.format(dates.length)} UTC days; ${opens}.`
    + (state.past ? " At 50 a day is in the middle of its year." : "");

  if (state.layout === "overlay") {
    draw([{
      element: panel(
        "Overlaid",
        `${picked.length} series, one value per UTC day, ${unitsSay(picked, table)}${scaleSays(picked, table)}`
        + `${crowdingSays(picked, table)} ${axis}`,
        `${andList(picked)}, drawn together against the date`,
        picked.filter(questionOf).map((name) => `${name}: ${questionOf(name)}`
          + (picked.length === 1 && !state.past ? ` ${QUESTIONS[name].reads}` : "")),
      ),
      option: overlayOption(picked, table, options),
    }]);
  } else {
    draw(picked.map((name) => ({
      element: panel(
        questionOf(name) || name,
        `${named(name)}One value per UTC day, ${unitsSay([name], table)}${scaleSays([name], table)} ${axis}`,
        `${name} against the date`,
      ),
      option: singleSeriesOption(name, table, options),
    })));
  }
}

// ------------------------------------------------------------------ the table

function useTable(table, { swings = null, source = "" } = {}) {
  state.table = table;
  state.swings = swings;
  state.source = source;
  el["picker-sub"].textContent = source;
  syncSelections();
  syncList();
  render();
}

/** What a selection comes to against this table. */
function seriesOf(selection) {
  if (state.table === null) return [];
  // The candlestick is one drawn thing made of four series, and picking it is
  // picking the drawn thing, not the four.
  return selection.id === "candles"
    ? [CANDLESTICK_LABEL]
    : selectionFor(selection, state.table);
}

/**
 * Which selection button is pressed, worked out rather than remembered.
 *
 * A selection is a starting point and not a state: a reader presses one and
 * then adds whatever else they came for, which is why the link holds the
 * series and not which button produced them. So a button is pressed when the
 * picked set is exactly its own -- and it lights for a link that names those
 * series just as it does for a press, which is the same thing happening.
 */
function syncSelections() {
  for (const button of el.selections.children) {
    const selection = SELECTIONS.find((one) => one.id === button.dataset.selection);
    const names = seriesOf(selection);
    // A pinned commit can be older than a dataset, and a button that draws
    // nothing is not one to offer.
    button.disabled = state.table !== null && names.length === 0;
    const exact = names.length > 0 && names.length === state.picked.size
      && names.every((name) => state.picked.has(name));
    button.setAttribute("aria-pressed", String(exact));
  }
}

/** Everything that follows a change a reader made: the list, the charts, the
 * address bar. */
function changed() {
  syncSelections();
  syncList();
  render();
  writeUrl();
}

function pick(selection) {
  state.picked = new Set(seriesOf(selection));
  changed();
}

/**
 * The swings, or none. They need an ATR window's worth of days before there is
 * a threshold to measure a reversal against, and a table too short for that is
 * a table to draw without the overlay rather than one to refuse.
 */
function swingsOf(rows) {
  try {
    return detectSwings(rows).swings;
  } catch (ignored) {
    return null;
  }
}

// What the link itself could not be read, said on every load: the parameters
// it named are still the ones this page went on ignoring.
const linkProblem = asked.issues.length === 0
  ? ""
  : `This link was not fully understood: ${asked.issues.join("; ")}.`;

/**
 * What the link asked to see, once the table that can answer it is here.
 *
 * A link that named no series gets the first selection and is left alone: the
 * address bar is not rewritten into a list of names the reader never chose, so
 * a bare link stays bare and keeps meaning "open on the price" however the
 * selections are composed by then.
 */
function applyLink() {
  if (asked.state.series === null) {
    state.picked = new Set(seriesOf(SELECTIONS[0]));
    syncSelections();
    syncList();
    render();
    return;
  }
  // Everything the table holds, retired or not: a saved link still draws.
  const holds = new Set([...pickable(), ...Object.keys(state.table.series)]);
  const wanted = asked.state.series.map(fromUrlName);
  const missing = wanted.filter((name) => !holds.has(name));
  state.picked = new Set(wanted.filter((name) => holds.has(name)));
  if (missing.length > 0) {
    say([linkProblem, `This link named ${missing.length === 1 ? "a series" : `${missing.length} series`}`
      + ` the data does not hold: ${missing.join(", ")}.`].filter(Boolean).join(" "));
  }
  changed();
}

async function load() {
  say(linkProblem);
  el["picker-sub"].textContent = "Reading the published datasets…";
  try {
    const published = await loadPublished({
      commit: asked.state.data, also: ["fees", "coins", "addresses"],
    });
    const table = tableFrom(published);
    const offered = table.groups
      .map(({ name, series }) => ({ name, count: series.filter((one) => !isRetired(one)).length }))
      .filter(({ count }) => count > 0);
    const groups = offered.map(({ name, count }) => `${name} ${count}`).join(", ");
    const count = offered.reduce((sum, group) => sum + group.count, 0);
    useTable(table, {
      swings: swingsOf(published.price),
      source: `${count} series from the published datasets — ${groups}.`
        + ` Type ? in the filter to list the ${Object.keys(QUESTIONS).length} that answer a question.`
        + " Only days that have finished: every rolling feature here would"
        + " otherwise be worked out from a part of a day.",
    });
    showPinned(el.pinned, published.source, published.coverage.through);
    applyLink();
  } catch (failure) {
    const why = failure instanceof DataError ? failure.message : String(failure?.message ?? failure);
    // The way to try again is the browser's own refresh, which this page has
    // no button for and needs none: the link holds the whole view, so a
    // refresh comes back to the same one. Said here because a reader looking
    // at an empty page has no other reason to think so.
    say(`The datasets could not be read: ${why} Refreshing the page tries again.`);
    el["picker-sub"].textContent = "Nothing loaded.";
  }
}

// -------------------------------------------------------------------- wiring

function buildSelections() {
  el.selections.replaceChildren(...SELECTIONS.map((selection) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.selection = selection.id;
    button.textContent = selection.label;
    button.setAttribute("aria-pressed", "false");
    button.setAttribute("title", selection.about);
    button.addEventListener("click", () => pick(selection));
    return button;
  }));
}

function toggle(button, read, write, label = null) {
  const show = () => {
    button.setAttribute("aria-pressed", String(read()));
    // A switch that names the state it is in, for the one control whose two
    // states are both things rather than a thing and its absence.
    if (label) button.textContent = label(read());
  };
  button.addEventListener("click", () => {
    write(!read());
    show();
    render();
    writeUrl();
  });
  show();
}

function wire() {
  // The filter is not in the link: it says which names are on show, not which
  // series are drawn, and a link reproduces what a reader sees on the charts.
  el.filter.addEventListener("input", syncList);
  el.series.addEventListener("change", () => {
    readList();
    syncSelections();
    render();
    writeUrl();
  });

  el["select-all"].addEventListener("click", () => {
    state.picked = new Set(pickable());
    changed();
  });
  el["select-visible"].addEventListener("click", () => {
    for (const name of listed()) state.picked.add(name);
    changed();
  });
  el["select-none"].addEventListener("click", () => {
    state.picked = new Set();
    changed();
  });

  toggle(el.layout, () => state.layout === "stacked", (on) => {
    state.layout = on ? "stacked" : "overlay";
  });
  toggle(
    el.scale,
    () => state.scale === "log",
    (on) => { state.scale = on ? "log" : "linear"; },
    (on) => (on ? "Log scale" : "Linear scale"),
  );
  toggle(el.swings, () => state.swings_on, (on) => { state.swings_on = on; });
  toggle(el.pivots, () => state.pivots, (on) => { state.pivots = on; });
  toggle(el.past, () => state.past, (on) => { state.past = on; });

  let wasNarrow = isNarrow();
  globalThis.addEventListener("resize", () => {
    // Crossing the narrow mark changes the grid, which is in the option and
    // not in the canvas: resizing alone would leave the margins of the width
    // the page was opened at.
    if (isNarrow() !== wasNarrow) {
      wasNarrow = isNarrow();
      render();
      return;
    }
    for (const chart of state.charts) chart.resize();
  });
}

grab();
buildSelections();
wire();
installCopyLink(el.copy, {
  commit: asked.state.data,
  // Asked at the moment of the click, not when the button was wired: what the
  // page is showing by then is the thing being linked to.
  search: (commit) => writeSearch(urlState(commit), { shape: EXPLORER }),
});
installTheme(el.theme, render);
load();
