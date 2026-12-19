// The explorer: every series the published datasets yield, on one date axis.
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
  CANDLESTICK_LABEL,
  extentOf,
  hasCandlestick,
  overlayOption,
  pulseTheme,
  singleSeriesOption,
} from "./charts.js";
import { DataError, loadPublished, parseFeatureCsv } from "./data.js";
import { grouped } from "./plots.js";
import { SELECTIONS, selectionFor, tableFrom } from "./features/table.js";
import { detectSwings } from "./features/swings.js";
import { installTheme } from "./theme.js";

const THEME = "pulse";

const state = {
  table: null,
  swings: null,
  // Where the table came from, for the line under the picker.
  source: "",
  picked: new Set(),
  layout: "overlay",
  swings_on: true,
  pivots: false,
  charts: [],
};

const el = {};
const IDS = [
  "theme", "problem", "selections", "layout", "swings", "pivots", "filter",
  "series", "select-all", "select-visible", "select-none", "picker-sub",
  "panels", "reload", "open-file", "file-input", "picked-count",
];

function grab() {
  for (const id of IDS) el[id] = document.getElementById(id);
}

function say(what) {
  el.problem.textContent = what;
  el.problem.hidden = what === "";
}

// ------------------------------------------------------------------- picking

/** Every name a reader can pick, the candlestick included where it is real. */
function pickable() {
  if (state.table === null) return [];
  const names = Object.keys(state.table.series);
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
  return pickable().filter((name) => !needle || name.toLowerCase().includes(needle));
}

function syncList() {
  const names = listed();
  el.series.replaceChildren(...names.map((name) => {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = `${name}  ·  ${groupOf(name)}`;
    option.selected = state.picked.has(name);
    return option;
  }));
  syncCount(names.length);
}

/** How much of the table is picked, and how much of it the filter is showing. */
function syncCount(listedCount = listed().length) {
  // Not "of 79": the subtitle above already says how many series the table
  // holds, and this counts the candlestick too, which is not one of them.
  el["picked-count"].textContent = `${state.picked.size} picked, ${listedCount} listed`;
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
 */
function panel(heading, about, label) {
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
  section.append(title, sub, plot);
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
    state.charts.push(chart);
  }
  if (state.charts.length > 1) echarts.connect(THEME);
}

const andList = (names) => (names.length <= 3
  ? names.join(", ")
  : `${names.slice(0, 3).join(", ")} and ${names.length - 3} more`);

function render() {
  clearCharts();
  if (state.table === null) return;

  const picked = pickable().filter((name) => state.picked.has(name));
  el.pivots.disabled = !state.swings_on;
  if (picked.length === 0) {
    const empty = document.createElement("p");
    empty.className = "note";
    empty.textContent = "Nothing picked yet. Choose a selection above, or pick series by hand.";
    el.panels.appendChild(empty);
    return;
  }

  const swings = state.swings_on ? state.swings : null;
  // One window for all of them, worked out from everything picked: stacked
  // charts are zoom-linked, so starting them at different places would have
  // the first interaction jump them all somewhere none of them began.
  const options = { swings, showPivots: state.pivots, window: extentOf(state.table, picked) };
  // What the axis covers, which is the whole table, and not what the view
  // opens on, which is only where the picked series have days. Saying the
  // first without the second reads as a mistake when the axis starts in 2018
  // and this sentence starts in 2009.
  const dates = state.table.dates;
  const axis = `The axis runs ${dates[0]} to ${dates[dates.length - 1]}, ${
    grouped.format(dates.length)} UTC days; the view opens where the data does.`;

  if (state.layout === "overlay") {
    draw([{
      element: panel(
        "Overlaid",
        `${picked.length} series on one pair of axes. ${axis}`,
        `${andList(picked)}, drawn together against the date`,
      ),
      option: overlayOption(picked, state.table, options),
    }]);
  } else {
    draw(picked.map((name) => ({
      element: panel(name, axis, `${name} against the date`),
      option: singleSeriesOption(name, state.table, options),
    })));
  }
}

// ------------------------------------------------------------------ the table

function useTable(table, { swings = null, source = "" } = {}) {
  state.table = table;
  state.swings = swings;
  state.source = source;
  // A name the new table does not hold is dropped rather than kept for a
  // table it might come back in: the picker shows what is here now.
  const holds = new Set(pickable());
  state.picked = new Set([...state.picked].filter((name) => holds.has(name)));
  el["picker-sub"].textContent = source;
  syncList();
  render();
}

function pick(selection) {
  state.picked = new Set(selectionFor(selection, state.table));
  if (selection.id === "candles") state.picked = new Set([CANDLESTICK_LABEL]);
  for (const button of el.selections.children) {
    button.setAttribute("aria-pressed", String(button.dataset.selection === selection.id));
  }
  syncList();
  render();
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

async function load() {
  say("");
  el["picker-sub"].textContent = "Reading the published datasets…";
  try {
    const published = await loadPublished();
    const table = tableFrom(published);
    const groups = table.groups.map((group) => `${group.name} ${group.series.length}`).join(", ");
    useTable(table, {
      swings: swingsOf(published.price),
      source: `${Object.keys(table.series).length} series from the published datasets — ${groups}.`,
    });
    const first = SELECTIONS[0];
    if (state.picked.size === 0) pick(first);
  } catch (failure) {
    const why = failure instanceof DataError ? failure.message : String(failure?.message ?? failure);
    say(`The datasets could not be read: ${why}`);
    el["picker-sub"].textContent = "Nothing loaded.";
  }
}

async function openFile(file) {
  try {
    // A table from elsewhere, to look at or to compare against. It has no
    // swings: those are detected from the published candles, and this file's
    // days are its own.
    const parsed = parseFeatureCsv(await file.text(), file.name);
    useTable(
      { ...parsed, groups: [{ name: file.name, series: Object.keys(parsed.series) }] },
      { source: `${Object.keys(parsed.series).length} series read from ${file.name}.` },
    );
  } catch (failure) {
    say(`${file.name} could not be read: ${failure.message}`);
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

function toggle(button, read, write) {
  button.addEventListener("click", () => {
    write(!read());
    button.setAttribute("aria-pressed", String(read()));
    render();
  });
  button.setAttribute("aria-pressed", String(read()));
}

function wire() {
  el.filter.addEventListener("input", syncList);
  el.series.addEventListener("change", () => { readList(); render(); });

  el["select-all"].addEventListener("click", () => {
    state.picked = new Set(pickable());
    syncList();
    render();
  });
  el["select-visible"].addEventListener("click", () => {
    for (const name of listed()) state.picked.add(name);
    syncList();
    render();
  });
  el["select-none"].addEventListener("click", () => {
    state.picked = new Set();
    syncList();
    render();
  });

  toggle(el.layout, () => state.layout === "stacked", (on) => {
    state.layout = on ? "stacked" : "overlay";
  });
  toggle(el.swings, () => state.swings_on, (on) => { state.swings_on = on; });
  toggle(el.pivots, () => state.pivots, (on) => { state.pivots = on; });

  el.reload.addEventListener("click", load);
  el["open-file"].addEventListener("click", () => el["file-input"].click());
  el["file-input"].addEventListener("change", async () => {
    const file = el["file-input"].files && el["file-input"].files[0];
    if (file) await openFile(file);
    el["file-input"].value = "";
  });

  globalThis.addEventListener("resize", () => {
    for (const chart of state.charts) chart.resize();
  });
}

grab();
buildSelections();
wire();
installTheme(el.theme, render);
load();
