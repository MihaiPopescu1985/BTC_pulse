// The shell: it knows about views, not about charts.
//
// A view either builds one chart from the data it loads (a prepared view), or
// declares itself an explorer and lets the series be picked by hand. Adding a
// view means writing a module in views/ and naming it in VIEWS below; nothing
// here needs to change.

import { CANDLESTICK_LABEL, overlayOption, pulseTheme, singleSeriesOption } from "./charts.js";
import { installTheme } from "./theme.js";
import * as price from "./views/price.js";
import * as amounts from "./views/amounts.js";
import * as bands from "./views/bands.js";
import * as explore from "./views/explore.js";
import * as onchain from "./views/onchain.js";

const VIEWS = [price, amounts, bands, explore, onchain];

const state = {
  active: VIEWS[0],
  loaded: new Map(), // view id -> whatever its load() returned
  selected: new Map(), // view id -> Set of series names
  charts: [],
  group: "viewer",
};

const el = {};

function grab() {
  for (const id of [
    "theme",
    "viewTabs",
    "charts",
    "status",
    "summary",
    "sidebarDescription",
    "mainTitle",
    "explorerPanel",
    "searchInput",
    "seriesSelect",
    "selectAll",
    "selectVisible",
    "clearSelection",
    "layoutRow",
    "swingRow",
    "showSwings",
    "showPivots",
    "reload",
    "openFile",
    "fileInput",
  ]) {
    el[id] = document.getElementById(id);
  }
}

function setStatus(text) {
  el.status.textContent = text;
}

function setSummary(text) {
  el.summary.textContent = text;
}

function layoutMode() {
  const checked = el.layoutRow.querySelector('input[name="layout"]:checked');
  return checked ? checked.value : "overlay";
}

function selectionFor(view) {
  if (!state.selected.has(view.id)) {
    state.selected.set(view.id, new Set(view.defaultSelection || []));
  }
  return state.selected.get(view.id);
}

// ---------------------------------------------------------------- series list

function syncSeriesList(filterText = "") {
  const view = state.active;
  const loaded = state.loaded.get(view.id);
  el.seriesSelect.innerHTML = "";
  if (!view.explorer || !loaded) return;

  const selection = selectionFor(view);
  const needle = filterText.trim().toLowerCase();
  const names = view
    .seriesNames(loaded.payload)
    .filter((name) => !needle || name.toLowerCase().includes(needle));

  for (const name of names) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    option.selected = selection.has(name);
    el.seriesSelect.appendChild(option);
  }
}

function readSelectionFromList() {
  const view = state.active;
  const loaded = state.loaded.get(view.id);
  if (!loaded) return;
  const selection = selectionFor(view);
  // Only the names currently listed are up for change: a name filtered out of
  // the list stays selected rather than being silently dropped.
  for (const option of el.seriesSelect.options) {
    if (option.selected) selection.add(option.value);
    else selection.delete(option.value);
  }
}

// -------------------------------------------------------------------- drawing

function disposeCharts() {
  for (const chart of state.charts) chart.dispose();
  state.charts = [];
  echarts.disconnect(state.group);
}

function chartCard(title, tall) {
  const card = document.createElement("section");
  card.className = "chart-card";
  const header = document.createElement("div");
  header.className = "chart-header";
  header.textContent = title;
  card.appendChild(header);
  const body = document.createElement("div");
  body.className = `chart${tall ? " stacked" : ""}`;
  card.appendChild(body);
  el.charts.appendChild(card);
  return body;
}

const THEME = "pulse";

function draw(targets) {
  // Registered here rather than once at startup: the tokens answer differently
  // in light and in dark, and every draw is either the first or one that
  // follows a change of mode.
  echarts.registerTheme(THEME, pulseTheme());
  for (const target of targets) {
    const chart = echarts.init(target.element, THEME, { renderer: "canvas" });
    chart.group = state.group;
    chart.setOption(target.option, true);
    state.charts.push(chart);
  }
  if (state.charts.length > 1) echarts.connect(state.group);
}

function renderPrepared(view, loaded) {
  draw([{ element: chartCard(view.title, false), option: view.buildOption(loaded) }]);
  setStatus(`${view.title} — ${loaded.source}`);
  setSummary(view.description);
}

function renderExplorer(view, loaded) {
  const selected = view.seriesNames(loaded.payload).filter((name) => selectionFor(view).has(name));
  const rows = loaded.payload.dates.length;
  const seriesCount = Object.keys(loaded.payload.series).length;

  if (selected.length === 0) {
    el.charts.innerHTML = `<div class="empty">Pick one or more series from the list.</div>`;
    setStatus("No series selected");
    setSummary(`${rows} rows · ${seriesCount} series`);
    return;
  }

  const swings = view.hasSwings && el.showSwings.checked ? loaded.swings : null;
  const options = { swings, showPivots: el.showPivots.checked };
  const mode = layoutMode();

  if (mode === "overlay") {
    draw([
      {
        element: chartCard("Overlay", false),
        option: overlayOption(selected, loaded.payload, options),
      },
    ]);
  } else {
    draw(
      selected.map((name) => ({
        element: chartCard(name, true),
        option: singleSeriesOption(name, loaded.payload, options),
      })),
    );
  }

  setStatus(`${selected.length} of ${seriesCount} series, ${mode} — ${loaded.source}`);
  let note = "";
  if (view.hasSwings) {
    if (!loaded.swings) note = " · swings unavailable";
    else note = el.showSwings.checked ? " · swings on" : " · swings off";
  }
  setSummary(`${rows} rows · ${seriesCount} series${note}`);
}

function render() {
  disposeCharts();
  el.charts.innerHTML = "";
  const view = state.active;
  const loaded = state.loaded.get(view.id);
  if (!loaded) {
    el.charts.innerHTML = `<div class="empty">Nothing loaded.</div>`;
    return;
  }
  if (view.explorer) renderExplorer(view, loaded);
  else renderPrepared(view, loaded);
}

// ---------------------------------------------------------------- view change

function syncChrome() {
  const view = state.active;
  el.mainTitle.textContent = view.title;
  el.sidebarDescription.textContent = view.description;
  el.explorerPanel.classList.toggle("hidden", !view.explorer);
  el.swingRow.classList.toggle("hidden", !view.hasSwings);
  el.openFile.classList.toggle("hidden", !view.acceptsFile);
  for (const button of el.viewTabs.querySelectorAll("button")) {
    button.classList.toggle("active", button.dataset.view === view.id);
  }
}

async function activate(view, { force = false } = {}) {
  state.active = view;
  syncChrome();
  if (force || !state.loaded.has(view.id)) {
    el.charts.innerHTML = `<div class="empty">Loading…</div>`;
    setStatus(`Loading ${view.title}…`);
    try {
      state.loaded.set(view.id, await view.load());
    } catch (error) {
      state.loaded.delete(view.id);
      el.charts.innerHTML = "";
      setStatus(`Could not load: ${error.message}`);
      setSummary("Nothing loaded");
      return;
    }
  }
  syncSeriesList(el.searchInput.value);
  render();
}

function buildTabs() {
  for (const view of VIEWS) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "tab-button";
    button.dataset.view = view.id;
    button.textContent = view.label;
    button.addEventListener("click", () => activate(view));
    el.viewTabs.appendChild(button);
  }
}

function wire() {
  el.searchInput.addEventListener("input", () => syncSeriesList(el.searchInput.value));
  el.seriesSelect.addEventListener("change", () => {
    readSelectionFromList();
    render();
  });

  el.selectAll.addEventListener("click", () => {
    const view = state.active;
    const loaded = state.loaded.get(view.id);
    if (!loaded) return;
    state.selected.set(view.id, new Set(view.seriesNames(loaded.payload)));
    syncSeriesList(el.searchInput.value);
    render();
  });

  el.selectVisible.addEventListener("click", () => {
    const selection = selectionFor(state.active);
    for (const option of el.seriesSelect.options) selection.add(option.value);
    syncSeriesList(el.searchInput.value);
    render();
  });

  el.clearSelection.addEventListener("click", () => {
    state.selected.set(state.active.id, new Set());
    syncSeriesList(el.searchInput.value);
    render();
  });

  for (const input of el.layoutRow.querySelectorAll('input[name="layout"]')) {
    input.addEventListener("change", render);
  }
  el.showSwings.addEventListener("change", render);
  el.showPivots.addEventListener("change", render);

  el.reload.addEventListener("click", () => activate(state.active, { force: true }));

  el.openFile.addEventListener("click", () => el.fileInput.click());
  el.fileInput.addEventListener("change", async () => {
    const file = el.fileInput.files && el.fileInput.files[0];
    if (!file) return;
    const view = state.active;
    try {
      state.loaded.set(view.id, view.loadFromText(await file.text(), file.name));
      state.selected.delete(view.id);
      syncSeriesList(el.searchInput.value);
      render();
    } catch (error) {
      setStatus(`Could not read ${file.name}: ${error.message}`);
    }
    el.fileInput.value = "";
  });

  window.addEventListener("resize", () => {
    for (const chart of state.charts) chart.resize();
  });
}

grab();
buildTabs();
wire();
// The charts hold resolved colours rather than tokens, because ECharts cannot
// read a CSS variable, so switching the theme has to build them again.
installTheme(el.theme, render);
activate(VIEWS[0]);
