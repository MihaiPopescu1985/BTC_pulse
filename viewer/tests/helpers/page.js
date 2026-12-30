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

/** A run of days from a start, as the datasets each spell them. */
export function sampleData({ first = "2024-01-01", days = 400 } = {}) {
  const day = (index) => new Date(Date.parse(`${first}T00:00:00Z`) + index * MS_PER_DAY)
    .toISOString().slice(0, 10);
  const price = [];
  const amounts = {};
  const fees = [];
  const coins = [];
  const bands = ["0-0.001 BTC", "0.001-0.01 BTC", "1000+ BTC"];
  const addresses = [["date", ...bands.map((band) => `addresses with ${band}`),
    ...bands.map((band) => `bitcoin in addresses with ${band}`)]];
  const txSize = [["date", ...bands]];
  for (let index = 0; index < days; index += 1) {
    const date = day(index);
    const close = 20000 + index * 10;
    price.push({ timestamp: date, open: close - 5, high: close + 9, low: close - 9, close, volume: 1 });
    amounts[date] = 100000 + index;
    fees.push({ date, fees: 10 + index, median_rate: 1 + index / 100 });
    coins.push({ date, created: 1000 + index, spent: 1200 });
    addresses.push([date, 9000 + index, 500 + index, 2, 5.5, 2.5, 2000 + index]);
    txSize.push([date, 100 + index, 50 + index, 1 + (index % 7)]);
  }
  // Only the last ten days have one: it is the youngest of the datasets.
  const forecast = price.slice(-10).map(({ timestamp }, index, all) => ({
    date: timestamp, chance: 0.75, further: index === all.length - 1 ? null : index % 2 === 0,
  }));
  const forecast2 = forecast.map((row) => ({ ...row, chance: 0.6249 }));
  return { price, amounts, txSize, fees, coins, addresses, forecast, forecast2, first, last: day(days - 1) };
}

/**
 * The same sample, ending on the day the test runs. The dashboard reads the
 * real clock, so this is how a test gets the live case: a dataset that has
 * gained a part of today, which is the row the page has to draw apart from the
 * days that are over. Without it every sample ends in the past, where every
 * day it holds has finished.
 */
export function sampleDataToToday({ days = 400 } = {}) {
  const today = new Date().toISOString().slice(0, 10);
  const first = new Date(Date.parse(`${today}T00:00:00Z`) - (days - 1) * MS_PER_DAY)
    .toISOString().slice(0, 10);
  return { ...sampleData({ first, days }), today };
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
  selected: false,
  value: "",
  clientWidth: 900,
  clientHeight: 300,
  appendChild(kid) { this.children.push(kid); return kid; },
  append(...kids) { this.children.push(...kids); },
  replaceChildren(...kids) { this.children = [...kids]; },
  // Everything written into this element, strings and children alike: a
  // byline built out of append() calls has no textContent of its own.
  allText() {
    return this.children.reduce(
      (all, kid) => all + (typeof kid === "string" ? kid : kid.allText()),
      this.textContent,
    );
  },
  /** Every href under this element, in order. */
  links() {
    return this.children.flatMap((kid) => (typeof kid === "string"
      ? []
      : [...(kid.attrs.href !== undefined || kid.href !== undefined ? [kid.href ?? kid.attrs.href] : []), ...kid.links()]));
  },
  addEventListener(name, fn) { this.listeners[name] = fn; },
  setAttribute(name, value) { this.attrs[name] = value; },
  getAttribute(name) { return this.attrs[name] ?? null; },
  click() { this.listeners.click?.(); },
  /** A reader typing in a field or choosing from a list. */
  enter(value) { this.value = value; this.listeners.change?.(); },
  /** A reader following a link, which the page catches to stay put. */
  follow() {
    let stopped = false;
    this.listeners.click?.({ preventDefault() { stopped = true; } });
    return stopped;
  },
});

const IDS = [
  "copy", "coverage", "explorer", "fig-amount", "fig-amount-under",
  "fig-price", "fig-price-under", "fig-transactions", "fig-transactions-under",
  "forecast-chance", "forecast-decided", "forecast-list", "forecast-score", "forecast-table", "panel-forecast",
  "panel-price", "panel-similar", "pinned", "plot-price", "presets", "price-sub",
  "problem", "running", "synced",
  "scale", "similar-day", "similar-latest", "similar-length", "similar-list",
  "similar-sub", "theme", "through",
];

/** A chart, as much of one as the dashboard can tell. */
function fakeChart() {
  return {
    group: "",
    option: {},
    zoom: { start: 0, end: 100 },
    handlers: {},
    resizes: 0,
    sets: 0,
    dispatched: [],
    setOption(given, notMerge) {
      this.sets += 1;
      this.option = notMerge ? { ...given } : { ...this.option, ...given };
      // What the bug was about: a replaced option is a new chart in the same
      // box, and its zoom starts at the whole range again.
      if (notMerge) this.zoom = { start: 0, end: 100 };
    },
    getOption() { return { ...this.option, dataZoom: [this.zoom] }; },
    on(name, fn) { this.handlers[name] = fn; },
    resize() { this.resizes += 1; },
    disposed: false,
    dispose() { this.disposed = true; },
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
  modified = null,
  generated = null,
  catalog = true,
} = {}) {
  const elements = Object.fromEntries(IDS.map((id) => [id, element(id)]));
  let leave;
  const left = new Promise((resolve) => { leave = resolve; });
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
    // A page that sends its reader elsewhere stops where it is and never
    // finishes loading, so this is what the mount waits for as well.
    replace: (url) => leave(url),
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
    // Left out where a sample has none, which is a commit older than the dataset.
    ...(data.coins ? { "daily_coins.json": data.coins } : {}),
    ...(data.addresses ? { "daily_addresses.json": data.addresses } : {}),
    ...(data.fees ? { "daily_fees.json": data.fees } : {}),
    ...(data.forecast ? { "daily_range_forecast.json": data.forecast } : {}),
    ...(data.forecast2 ? { "daily_range_forecast_2.json": data.forecast2 } : {}),
  };
  // The catalogue, which is where the page learns when the datasets were
  // written. `generated: null` is a host that serves one without the field,
  // which is every commit pinned from before it had one; leaving `catalog`
  // out altogether is a host that has no catalogue at all, and the page has
  // to survive both.
  if (catalog !== null) {
    bodies["catalog.json"] = generated === null ? {} : { generated };
  }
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
      : {
        ok: true,
        status: 200,
        json: async () => body,
        // What a host says about the file, which is how the page knows when
        // anybody last synchronised it.
        headers: { get: (name) => (name === "last-modified" ? modified : null) },
      };
  };

  // A fresh copy per mount: an ES module is cached by URL, and these tests
  // need a page that has not been clicked on yet.
  mounted += 1;
  const sentTo = await Promise.race([
    import(`../../dashboard.js?mount=${mounted}`).then(() => null), left]);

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
    /** Where the page sent its reader instead of opening, or null. */
    sentTo,
    asked: () => [...asked],
    url: () => globalThis.__url,
    text: (id) => elements[id].textContent,
    preset: (name) => control("presets", name),
    /** The window a chart is showing, as days. */
    window: (id) => {
      const chart = charts[id];
      const { min, max } = chart.option.xAxis;
      const at = (percent) => new Date(min + ((max - min) * percent) / 100)
        .toISOString().slice(0, 10);
      return { from: at(chart.zoom.start), to: at(chart.zoom.end) };
    },
    /** The matched windows, as a reader reads them off the table. */
    matches: () => elements["similar-list"].children.map((row) => ({
      window: row.children[0].allText(),
      href: row.children[0].links()[0],
      distance: row.children[1].textContent,
      similarity: row.children[2].textContent,
      show: () => row.children[0].children[0].follow(),
    })),
    /** Let the 150 ms debounce in settle() run out. */
    settled: () => new Promise((resolve) => { setTimeout(resolve, 200); }),
  };
}

const ARTICLE_IDS = ["theme", "title", "byline", "problem", "video", "prose", "footnote",
  "stage", "stage-wrap", "stage-count", "stage-previous", "stage-next", "stage-leave",
  "present-link"];

let articles = 0;

/**
 * The article page, mounted the same way. It needs no ECharts and no zoom:
 * what it does is read a file, compute the figures in it and write HTML.
 *
 * @param {{search?: string, files?: Record<string, string>, data?: object}} options
 */
export async function mountArticle({ search = "", files = {}, data = sampleData() } = {}) {
  const elements = Object.fromEntries(ARTICLE_IDS.map((id) => [id, element(id)]));
  // The page writes one thing into its own head: where the article it just
  // assembled really lives.
  elements.head = element("head");
  // The stage is driven by keys and by the buttons that do the same three
  // moves, so a test has to be able to press one and tap the other.
  const pressed = {};
  globalThis.document = {
    head: elements.head,
    body: element("body"),
    documentElement: element("html"),
    createElement: () => element(""),
    addEventListener(name, fn) { pressed[name] = fn; },
    // A figure's box is made by the page itself, so its id is not one of the
    // page's own and is answered for the same way the browser would.
    getElementById: (id) => (elements[id] ??= element(id)),
    querySelector: () => element("page"),
    title: "",
  };
  globalThis.getComputedStyle = () => ({
    color: "rgb(10,20,30)", fontFamily: "Manrope", getPropertyValue: () => "0",
  });
  globalThis.location = { search, pathname: "/viewer/article.html", origin: "http://127.0.0.1:8000" };
  globalThis.ResizeObserver = class { observe() {} };
  // A window to scale the stage against, and somewhere for a leave to land.
  globalThis.innerWidth = 1280;
  globalThis.innerHeight = 800;
  globalThis.addEventListener = () => {};
  globalThis.history = { replaceState(unused, title, url) { globalThis.__url = url; } };
  globalThis.__url = null;

  const figures = [];
  globalThis.echarts = {
    init: (where) => {
      const chart = fakeChart();
      chart.where = where?.id ?? "";
      figures.push(chart);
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
    if (where in files) {
      // Served both ways: an article is text and its results are JSON, and a
      // test writes each of them as the file it really is.
      return {
        ok: true,
        status: 200,
        text: async () => files[where],
        json: async () => JSON.parse(files[where]),
      };
    }
    const body = bodies[where.split("/").pop()];
    return body === undefined
      ? { ok: false, status: 404, statusText: "Not Found" }
      : { ok: true, status: 200, json: async () => body };
  };

  articles += 1;
  let failure = null;
  try {
    await import(`../../article-page.js?mount=${articles}`);
  } catch (thrown) {
    // The page reports what it cannot build; a test wants to see it either way.
    failure = thrown;
  }
  return {
    elements,
    asked: () => [...asked],
    failure,
    /** The charts the article drew, in the order it drew them. */
    figures: () => figures,
    title: () => globalThis.document.title,
    text: (id) => elements[id].allText(),
    links: (id) => elements[id].links(),
    html: () => elements.prose.innerHTML,
    url: () => globalThis.__url,
    /** A key the reader pressed, which is the only way to drive the stage. */
    press(key) {
      let stopped = false;
      pressed.keydown?.({ key, preventDefault() { stopped = true; } });
      return stopped;
    },
    /** What the stage is showing, as a reader would see it. */
    stage: () => ({
      shown: elements["stage-wrap"].hidden === false,
      aspect: elements.stage.dataset.aspect ?? null,
      clean: elements["stage-wrap"].dataset.clean === "yes",
      count: elements["stage-count"].textContent,
      html: elements.stage.innerHTML,
      transform: elements.stage.style.transform ?? "",
      label: elements.stage.getAttribute("aria-label"),
      // Which of the bar's buttons will take a tap. What they are called is
      // written in the markup, so it is checked against the markup.
      ends: Object.fromEntries(["stage-previous", "stage-next", "stage-leave"]
        .map((id) => [id, elements[id].disabled])),
    }),
    /** A button the reader tapped, which is all a reader on a phone has. */
    tap: (id) => elements[id].click(),
  };
}

let enriched = 0;

/**
 * The enrichment on a generated article page: the page is already written, so
 * the stub is the markup it would be read out of -- a JSON block of figures
 * and a box per figure -- and what is being watched is what the module adds.
 */
export async function mountLive({
  figures = [], results = null, width = 900, boxes = null,
} = {}) {
  const elements = Object.fromEntries(["theme", "prose", "figures"].map((id) => [id, element(id)]));
  elements.figures.textContent = JSON.stringify(figures);
  elements.prose.clientWidth = width;
  // Named apart from the list, so a test can write the case where the two
  // disagree -- which is the one worth having a stub for.
  for (const id of boxes ?? figures.map((figure) => figure.id)) elements[id] = element(id);

  globalThis.document = {
    body: element("body"),
    documentElement: element("html"),
    createElement: () => element(""),
    getElementById: (id) => elements[id] ?? null,
    querySelector: () => element("page"),
    title: "",
  };
  globalThis.getComputedStyle = () => ({
    color: "rgb(10,20,30)", fontFamily: "Manrope", getPropertyValue: () => "0",
  });
  globalThis.location = {
    search: "", pathname: "/articles/a-slug/index.html",
    origin: "http://127.0.0.1:8000",
    href: "http://127.0.0.1:8000/articles/a-slug/index.html",
  };
  globalThis.innerWidth = 1280;
  globalThis.addEventListener = () => {};
  globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
  globalThis.localStorage = { getItem: () => null, setItem() {} };
  globalThis.ResizeObserver = class { observe() {} };

  const drawn = [];
  globalThis.echarts = {
    init: (where) => {
      const chart = fakeChart();
      chart.where = where?.id ?? "";
      drawn.push(chart);
      return chart;
    },
    connect() {},
  };

  const asked = [];
  globalThis.fetch = async (path) => {
    asked.push(String(path));
    return results === null
      ? { ok: false, status: 404, statusText: "Not Found" }
      : { ok: true, status: 200, json: async () => results, text: async () => JSON.stringify(results) };
  };

  enriched += 1;
  let failure = null;
  try {
    await import(`../../article-live.js?mount=${enriched}`);
  } catch (thrown) {
    failure = thrown;
  }
  return { elements, failure, asked: () => [...asked], drawn: () => drawn };
}

let lists = 0;

/** The list page. It reads one file and writes a list; that is all it does. */
export async function mountList({ index = [] } = {}) {
  const elements = Object.fromEntries(["theme", "problem", "list"].map((id) => [id, element(id)]));
  globalThis.document = {
    body: element("body"),
    documentElement: element("html"),
    createElement: () => element(""),
    getElementById: (id) => elements[id] ?? null,
    querySelector: () => element("page"),
  };
  globalThis.fetch = async () => (index === null
    ? { ok: false, status: 404, statusText: "Not Found" }
    : { ok: true, status: 200, json: async () => index });

  lists += 1;
  let failure = null;
  try {
    await import(`../../articles-page.js?mount=${lists}`);
  } catch (thrown) {
    failure = thrown;
  }
  return {
    elements,
    failure,
    /** One entry per item, as the reader sees it. */
    items: () => elements.list.children.map((item) => ({
      text: item.allText(),
      href: item.links()[0],
    })),
  };
}

/** The names of the pages that carry the site header. */
export const PAGES = [
  "index.html", "articles.html", "article.html", "explore.html", "catalog.html",
];

/** One page's markup, as it is served. */
export function sourceOf(page) {
  return readFileSync(new URL(`../../${page}`, import.meta.url), "utf8");
}

/** One page's site header, with the one thing that is allowed to differ --
 * which entry names the page you are on -- taken out, and the whitespace
 * flattened so indentation is not a difference. */
export function headerOf(page) {
  const html = sourceOf(page);
  const found = html.match(/<header class="site">[\s\S]*?<\/header>/);
  if (!found) throw new Error(`${page} has no site header`);
  return found[0].replace(/ aria-current="page"/g, "").replace(/\s+/g, " ");
}

/** Every id a page's markup declares, so a stub's list cannot drift from it. */
export function idsInPage(page = "index.html") {
  const html = sourceOf(page);
  return [...html.matchAll(/id="([^"]+)"/g)].map((found) => found[1]).sort();
}

export { IDS };

let explorers = 0;

/**
 * The explorer, mounted the same way as the dashboard.
 *
 * Its ids come from its own markup rather than a list kept here, because the
 * page builds most of what it shows and a list would be a second place to
 * forget. What the page draws into is made at runtime, so the panels a test
 * reads are the ones it built, in the order it built them.
 */
export async function mountExplorer({
  search = "",
  data = sampleData(),
  modified = null,
  without = null,
  commits = [{ sha: "f".repeat(40) }],
  clipboard = true,
} = {}) {
  const elements = Object.fromEntries(idsInPage("explore.html").map((id) => [id, element(id)]));
  const made = [];
  const listeners = {};

  globalThis.document = {
    body: element("body"),
    documentElement: element("html"),
    createElement: () => element(""),
    getElementById: (id) => elements[id] ?? null,
    querySelector: () => element("page"),
  };
  globalThis.getComputedStyle = () => ({
    color: "rgb(10,20,30)", fontFamily: "Manrope", getPropertyValue: () => "0",
  });
  globalThis.innerWidth = 1280;
  globalThis.location = {
    search,
    pathname: "/viewer/explore.html",
    origin: "http://127.0.0.1:8000",
    href: `http://127.0.0.1:8000/viewer/explore.html${search}`,
  };
  globalThis.addEventListener = (name, fn) => { listeners[name] = fn; };
  globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
  globalThis.localStorage = { getItem: () => null, setItem() {} };
  globalThis.__url = null;
  globalThis.history = { replaceState(unused, title, url) { globalThis.__url = url; } };
  const copied = [];
  globalThis.navigator = {
    clipboard: {
      writeText: async (text) => {
        if (!clipboard) throw new Error("not allowed");
        copied.push(text);
      },
    },
  };

  globalThis.echarts = {
    themes: [],
    registerTheme(name, theme) { this.themes.push({ name, theme }); },
    init: () => { const chart = fakeChart(); made.push(chart); return chart; },
    connect() {},
    disconnect() {},
  };

  const bodies = {
    "daily_price.json": data.price,
    "daily_amounts.json": data.amounts,
    "daily_tx_size.json": data.txSize,
    ...(data.fees ? { "daily_fees.json": data.fees } : {}),
    ...(data.coins ? { "daily_coins.json": data.coins } : {}),
    ...(data.addresses ? { "daily_addresses.json": data.addresses } : {}),
  };
  // A host with one of them missing, which is what a half-finished sync
  // looks like from here.
  if (without) delete bodies[without];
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
      : {
        ok: true,
        status: 200,
        json: async () => body,
        headers: { get: (name) => (name === "last-modified" ? modified : null) },
      };
  };

  explorers += 1;
  await import(`../../app.js?mount=${explorers}`);
  // The page loads its datasets without being asked to wait for it.
  const settle = async () => {
    for (let turn = 0; turn < 20; turn += 1) {
      await new Promise((resolve) => { setTimeout(resolve, 0); });
    }
  };
  await settle();

  /** The series the list is showing, without the group written after each. */
  const listed = () => elements.series.children.map((option) => option.value);

  return {
    elements,
    /** Every chart ever built, including the ones a redraw threw away. */
    charts: made,
    /** The charts on the page now, which is what a reader is looking at. */
    drawn: () => made.filter((chart) => !chart.disposed),
    themes: () => globalThis.echarts.themes,
    asked: () => [...asked],
    copied,
    /** What the page has written into the address bar. */
    url: () => globalThis.__url,
    text: (id) => elements[id].textContent,
    listed,
    /** The panels the page built, as a reader reads them. */
    panels: () => elements.panels.children.map((section) => ({
      heading: section.children[0]?.textContent ?? "",
      asks: section.children.filter((one) => one.className === "asks")
        .flatMap((list) => list.children.map((item) => item.textContent)),
      sub: section.children.at(-2)?.textContent ?? "",
      label: section.children.at(-1)?.attrs["aria-label"] ?? "",
    })),
    /** One of the named selections, pressed. */
    selection: (label) => {
      const found = elements.selections.children.find((one) => one.textContent === label);
      if (!found) {
        throw new Error(`no "${label}" among ${elements.selections.children.map((c) => c.textContent)}`);
      }
      found.click();
      return found;
    },
    /** A reader choosing names in the list, which replaces what was chosen. */
    choose: (...names) => {
      for (const option of elements.series.children) {
        option.selected = names.includes(option.value);
      }
      elements.series.listeners.change?.();
    },
    /** A reader typing in the filter. */
    filter: (text) => {
      elements.filter.value = text;
      elements.filter.listeners.input?.();
    },
    /** A reader pressing Copy link, and what landed on the clipboard. */
    copyLink: async () => {
      elements.copy.click();
      await settle();
      return copied[copied.length - 1];
    },
    /** The browser window changing width, which the page hears about. */
    resizeTo: (width) => {
      globalThis.innerWidth = width;
      listeners.resize?.();
    },
    /** A reader dragging the zoom on the first chart, which the rest follow. */
    zoomTo: (start, end) => {
      const chart = made.filter((one) => !one.disposed)[0];
      chart.zoom = { start, end };
      chart.handlers.dataZoom?.({});
    },
    /** Let the 150 ms wait after a zoom run out. */
    settled: () => new Promise((resolve) => { setTimeout(resolve, 200); }),
    settle,
  };
}
