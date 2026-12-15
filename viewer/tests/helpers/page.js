// The dashboard, mounted in Node against the smallest stubs it will run on.
//
// dashboard.js is wiring: which chart is told what, and when. Three bugs in a
// row lived there -- a hidden chart that never caught up, a tooltip left over
// from a coarser detail, a rebuilt chart that forgot the period -- and none of
// them could be reached by testing the modules underneath. This mounts the
// real file and lets a test press the real buttons.
//
// The stubs model only what the dashboard asks of them. Two pieces of ECharts
// behaviour are modelled deliberately, because the bugs lived in them:
// replacing an option resets that chart's zoom, each chart holds its own, and
// a dispatched zoom echoes back as the same event a reader's would raise.

import { readFileSync } from "node:fs";

const MS_PER_DAY = 86400000;

/** A run of days from a start, as the three datasets each spell them. */
export function sampleData({ first = "2024-01-01", days = 400 } = {}) {
  const day = (index) => new Date(Date.parse(`${first}T00:00:00Z`) + index * MS_PER_DAY)
    .toISOString().slice(0, 10);
  const price = [];
  const amounts = {};
  const txSize = [["date", "0-0.001 BTC", "0.001-0.01 BTC", "1000+ BTC"]];
  for (let index = 0; index < days; index += 1) {
    const date = day(index);
    const close = 20000 + index * 10;
    price.push({ timestamp: date, open: close - 5, high: close + 9, low: close - 9, close, volume: 1 });
    amounts[date] = 100000 + index;
    txSize.push([date, 100 + index, 50 + index, 1 + (index % 7)]);
  }
  return { price, amounts, txSize, first, last: day(days - 1) };
}

const element = (id) => ({
  id,
  style: {},
  dataset: {},
  attrs: {},
  children: [],
  listeners: {},
  textContent: "",
  innerHTML: "",
  hidden: true,
  type: "",
  disabled: false,
  clientWidth: 900,
  clientHeight: 300,
  appendChild() {},
  append(...kids) { this.children.push(...kids); },
  addEventListener(name, fn) { this.listeners[name] = fn; },
  setAttribute(name, value) { this.attrs[name] = value; },
  getAttribute(name) { return this.attrs[name] ?? null; },
  click() { this.listeners.click?.(); },
});

const IDS = [
  "bands-sub", "charts", "copy", "coverage", "fig-amount", "fig-amount-under",
  "fig-price", "fig-price-under", "fig-transactions", "fig-transactions-under",
  "panel-amounts", "panel-bands", "panel-price", "panels", "pinned",
  "plot-amounts", "plot-bands", "plot-price", "presets", "problem", "scale",
  "theme", "through",
];

/** A chart, as much of one as the dashboard can tell. */
function fakeChart() {
  return {
    group: "",
    option: {},
    zoom: { start: 0, end: 100 },
    handlers: {},
    resizes: 0,
    dispatched: [],
    setOption(given, notMerge) {
      this.option = notMerge ? { ...given } : { ...this.option, ...given };
      // What the bug was about: a replaced option is a new chart in the same
      // box, and its zoom starts at the whole range again.
      if (notMerge) this.zoom = { start: 0, end: 100 };
    },
    getOption() { return { ...this.option, dataZoom: [this.zoom] }; },
    on(name, fn) { this.handlers[name] = fn; },
    resize() { this.resizes += 1; },
    dispatchAction(action) {
      this.dispatched.push(action);
      if (action.type !== "dataZoom") return;
      const { min, max } = this.option.xAxis;
      this.zoom = {
        start: ((action.startValue - min) / (max - min)) * 100,
        end: ((action.endValue - min) / (max - min)) * 100,
      };
      // A dispatched zoom comes back as an event, the same as a reader's.
      this.handlers.dataZoom?.({});
    },
    /** A zoom the reader did with the wheel, which fires the handler. */
    zoomTo(from, to) {
      const { min, max } = this.option.xAxis;
      const share = (when) => ((Date.parse(`${when}T00:00:00Z`) - min) / (max - min)) * 100;
      this.zoom = { start: share(from), end: share(to) };
      this.handlers.dataZoom?.({});
    },
  };
}

let mounted = 0;

/**
 * Load dashboard.js against the stubs and hand back the handles a test needs.
 *
 * @param {{search?: string, data?: ReturnType<typeof sampleData>}} options
 */
export async function mount({
  search = "",
  data = sampleData(),
  commits = [{ sha: "f".repeat(40) }],
  clipboard = true,
} = {}) {
  const elements = Object.fromEntries(IDS.map((id) => [id, element(id)]));
  const made = [];
  const charts = {};

  globalThis.document = {
    body: element("body"),
    documentElement: element("html"),
    createElement: () => { const made = element(""); return made; },
    getElementById: (id) => elements[id] ?? null,
    querySelector: () => element("page"),
  };
  globalThis.getComputedStyle = () => ({
    color: "rgb(10,20,30)", fontFamily: "Manrope", getPropertyValue: () => "0",
  });
  globalThis.innerWidth = 1280;
  globalThis.location = {
    search, pathname: "/viewer/", origin: "http://127.0.0.1:8000",
    href: `http://127.0.0.1:8000/viewer/${search}`,
  };
  const copied = [];
  globalThis.history = { replaceState(unused, title, url) { globalThis.__url = url; } };
  globalThis.navigator = {
    clipboard: {
      // A browser refuses this outside a gesture it trusts, or when the
      // reader has said no.
      writeText: async (text) => {
        if (!clipboard) throw new Error("not allowed");
        copied.push(text);
      },
    },
  };
  globalThis.ResizeObserver = class { observe() {} };
  globalThis.__url = null;

  globalThis.echarts = {
    init: (where) => {
      const chart = fakeChart();
      made.push(chart);
      // plot-price -> price, so a test names a chart the way the URL does.
      if (where?.id) charts[where.id.replace("plot-", "")] = chart;
      return chart;
    },
    connect() {},
  };

  const bodies = {
    "daily_price.json": data.price,
    "daily_amounts.json": data.amounts,
    "daily_tx_size.json": data.txSize,
  };
  const asked = [];
  globalThis.fetch = async (path) => {
    const where = String(path);
    asked.push(where);
    // `commits: null` is GitHub refusing: offline, or sixty questions already
    // asked from this address this hour.
    if (where.includes("api.github.com")) {
      return commits === null
        ? { ok: false, status: 403, statusText: "rate limit exceeded" }
        : { ok: true, status: 200, json: async () => commits };
    }
    const body = bodies[where.split("/").pop()];
    return body === undefined
      ? { ok: false, status: 404, statusText: "Not Found" }
      : { ok: true, status: 200, json: async () => body };
  };

  // A fresh copy per mount: an ES module is cached by URL, and these tests
  // need a page that has not been clicked on yet.
  mounted += 1;
  await import(`../../dashboard.js?mount=${mounted}`);

  const control = (id, label) => {
    const holder = elements[id];
    const found = holder.children.find((child) => child.textContent === label);
    if (!found) throw new Error(`no "${label}" among ${holder.children.map((c) => c.textContent)}`);
    return found;
  };

  return {
    elements,
    charts,
    data,
    copied,
    asked: () => [...asked],
    url: () => globalThis.__url,
    text: (id) => elements[id].textContent,
    preset: (name) => control("presets", name),
    chartButton: (label) => control("charts", label),
    /** The window a chart is showing, as days. */
    window: (id) => {
      const chart = charts[id];
      const { min, max } = chart.option.xAxis;
      const at = (percent) => new Date(min + ((max - min) * percent) / 100)
        .toISOString().slice(0, 10);
      return { from: at(chart.zoom.start), to: at(chart.zoom.end) };
    },
    /** Let the 150 ms debounce in settle() run out. */
    settled: () => new Promise((resolve) => { setTimeout(resolve, 200); }),
  };
}

/** The dashboard's own index.html, so the stub's id list cannot drift from it. */
export function idsInPage() {
  const html = readFileSync(new URL("../../index.html", import.meta.url), "utf8");
  return [...html.matchAll(/id="([^"]+)"/g)].map((found) => found[1]).sort();
}

export { IDS };
