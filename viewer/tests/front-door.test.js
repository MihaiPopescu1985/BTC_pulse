import test from "node:test";
import assert from "node:assert/strict";

import { existsSync, readFileSync } from "node:fs";

import { COVERED, coverageOf, mount } from "../home.js";

/* The site's front door: `/index.html`, `/llms.txt` and `/404.html`, which sit
 * at the repository root because that is what GitHub Pages serves.
 *
 * Spike 10.1 gave six agents the site root and watched two of them land on a
 * 404 and recover by guessing paths, and the rest learn a dataset's address by
 * reading three JavaScript files. These pages are the answer to that, so what
 * is tested here is the part that made them useless: whether a reader who does
 * not run scripts can still see the addresses, and whether the addresses are
 * real. */

const root = (name) => new URL(`../../${name}`, import.meta.url);
const text = (name) => readFileSync(root(name), "utf8");

const FILES = ["index.html", "llms.txt", "404.html"];

test("the front door exists where the host serves it", () => {
  for (const name of FILES) assert.ok(existsSync(root(name)), `${name} is missing`);
});

/* The point of the whole phase. If an address is only in a script, a reader
 * that fetches the page and does not run it sees a page about nothing, which
 * is what 10.1 measured.
 *
 * The front door no longer lists the three files: the catalogue describes them
 * properly and two descriptions would drift. So what the markup has to carry
 * is the way to the catalogue, and the catalogue -- being a file, not a page --
 * has to name them. One hop, and both ends of it are plain fetches. */
test("the markup alone leads to the data", () => {
  const html = text("index.html");
  assert.ok(html.includes("datasets/catalog.json"),
    "index.html never names the catalogue file");
  assert.ok(html.includes("viewer/catalog.html"),
    "index.html never links the catalogue page");
});

test("the catalogue names every dataset and where to get it", () => {
  const catalogue = JSON.parse(text("datasets/catalog.json"));
  const described = catalogue.datasets.map((entry) => entry.file);
  for (const { file } of COVERED) {
    assert.ok(described.includes(file), `the catalogue never describes ${file}`);
  }
  for (const entry of catalogue.datasets) {
    assert.ok(entry.urls.live.endsWith(entry.file), `${entry.file}: no live URL`);
    assert.ok(entry.urls.pinned.includes("{commit}"), `${entry.file}: no pinned URL`);
  }
});

test("llms.txt names every dataset, and a way to pin it", () => {
  const llms = text("llms.txt");
  for (const { file } of COVERED) {
    assert.ok(llms.includes(file), `llms.txt never names ${file}`);
  }
  assert.match(llms, /<commit>/, "llms.txt does not say how to pin a URL");
});

/* The brief for this step asked for exactly this check. A link in llms.txt is
 * read by something that will not look twice, so a dead one is worse than no
 * link: it is a confident wrong answer. */
test("every repository URL in llms.txt resolves to a file that exists", () => {
  const llms = text("llms.txt");
  const raw = [...llms.matchAll(
    /https:\/\/raw\.githubusercontent\.com\/MihaiPopescu1985\/BTC_pulse\/[^/]+\/([^\s)]+)/g,
  )].map((found) => found[1]);
  assert.ok(raw.length > 0, "no raw URLs found, so this test is checking nothing");
  // `<commit>` and `<file>` mark the pinning template, which is a shape and
  // not an address. Everything without a placeholder has to be real.
  const links = raw.filter((path) => !path.includes("<"));
  assert.ok(links.length > 0, "every URL was a template, so nothing was checked");
  for (const path of links) {
    assert.ok(existsSync(root(path)), `llms.txt links ${path}, which is not in the repository`);
  }
});

test("every page llms.txt points at on the site is a page of this site", () => {
  const llms = text("llms.txt");
  const pages = [...llms.matchAll(
    /https:\/\/mihaipopescu1985\.github\.io\/BTC_pulse\/([^\s)?]*)/g,
  )].map((found) => found[1]).filter((path) => path !== "");
  for (const path of pages) {
    const file = path.endsWith("/") ? `${path}index.html` : path;
    assert.ok(existsSync(root(file)), `llms.txt links ${path}, which is not in the repository`);
  }
});

/* The articles are listed in three places now -- `articles/index.json`, the
 * articles page, and llms.txt -- and only the first is written by anything.
 * A published article missing from llms.txt is invisible to a reader that only
 * reads llms.txt, which is the reader it was written for. */
test("llms.txt lists exactly the published articles", () => {
  const published = JSON.parse(text("articles/index.json")).map((entry) => entry.slug);
  const llms = text("llms.txt");
  const listed = [...llms.matchAll(/BTC_pulse\/articles\/([a-z0-9-]+)\//g)].map((found) => found[1]);
  assert.deepEqual([...new Set(listed)].sort(), [...published].sort());
});

/* The price series is the one thing on this site nobody may relicense, and the
 * sentence that says so is fixed. A front door that softened it would be the
 * most-read wrong statement of the terms on the site. */
test("the front door states the price terms in the one wording", () => {
  const sentence = "Source: Binance (BTCUSDT, public API). Not covered by BTC_pulse's "
    + "licenses; no rights are granted by BTC_pulse; use is subject to Binance's terms.";
  const flat = (name) => text(name).replace(/\s+/g, " ");
  for (const name of ["index.html", "llms.txt"]) {
    assert.ok(flat(name).includes(sentence), `${name} does not carry the price sentence verbatim`);
  }
});

/* `home.js` fills an element per dataset, found by id. A renamed id would
 * leave the figure reading "reading…" for ever, and nothing else would say so:
 * the page would look finished and be wrong about how much data there is. */
test("the page has a slot for every figure the module fills", () => {
  const html = text("index.html");
  assert.ok(html.includes('id="days"'), "index.html has no slot for the key figure");
  assert.ok(html.includes('id="days-under"'), "index.html has no slot under the key figure");
});

test("the front door carries the site's header and theme switch", () => {
  const html = text("index.html");
  for (const word of ["Dashboard", "Articles", "Explorer"]) {
    assert.ok(html.includes(word), `the header does not name ${word}`);
  }
  assert.match(html, /<button id="theme"/);
  /* One directory up from the viewer, so its links must reach down into it.
   * A copied header would 404 on every entry and look perfectly correct. */
  for (const page of ["viewer/index.html", "viewer/articles.html", "viewer/explore.html",
    "viewer/catalog.html"]) {
    assert.ok(html.includes(`href="${page}"`), `the header does not link ${page}`);
  }
});

/* Every reader, against the real files. This is here because the browser found
 * what the tests had not: the three readers do not return the same shape --
 * `readTxSize` returns `{labels, rows}` and the other two return the rows --
 * and calling them uniformly made the page say the file could not be read. The
 * unit tests above all passed, because none of them had run a reader. */
test("every covered dataset can actually be read and counted", async () => {
  const today = "2099-01-01";
  const read = async (path) => ({
    json: JSON.parse(readFileSync(root(path.replace(/^datasets\//, "datasets/")), "utf8")),
  });
  for (const entry of COVERED) {
    const seen = await coverageOf(entry, { today, read });
    assert.ok(seen.days > 0, `${entry.file}: no days were counted`);
    assert.match(seen.first, /^\d{4}-\d{2}-\d{2}$/, `${entry.file}: first day`);
    assert.match(seen.last, /^\d{4}-\d{2}-\d{2}$/, `${entry.file}: last day`);
    assert.ok(seen.first <= seen.last, `${entry.file}: the days run backwards`);
  }
});

/* The part-day is set aside, as it is everywhere else on the site. A front
 * door counting it would disagree with the dashboard about how much history
 * there is, and a reader could not tell which was wrong. */
test("the day in progress is not counted", async () => {
  const entry = COVERED.find((one) => one.key === "amounts");
  const read = async (path) => ({
    json: JSON.parse(readFileSync(root(path), "utf8")),
  });
  const all = await coverageOf(entry, { today: "2099-01-01", read });
  const upTo = await coverageOf(entry, { today: all.last, read });
  assert.equal(upTo.days, all.days - 1, "the last day was counted as complete");
});

/* What the tests above do not do is run `mount`, and that is where the page
 * broke. The figure was chosen inside a loop over per-dataset slots, so when
 * those slots were removed with the dataset list the loop filled nothing, the
 * figure stayed at zero, and the front door printed a dash -- live, and past
 * every test here, because each one tested a part and none assembled them.
 * So these mount a stub document, which is the smallest thing that would have
 * caught it. */
const slots = (...ids) => {
  const nodes = new Map(ids.map((id) => [id, { textContent: "" }]));
  return { nodes, getElementById: (id) => nodes.get(id) ?? null };
};

const fromFiles = async (path) => ({ json: JSON.parse(readFileSync(root(path), "utf8")) });

test("the key figure is filled from the data", async () => {
  const page = slots("days", "days-under");
  const seen = await mount(page, { today: "2099-01-01", read: fromFiles });

  assert.ok(seen.days > 0, "no days were counted");
  assert.equal(page.nodes.get("days").textContent, new Intl.NumberFormat("en-GB").format(seen.days));
  assert.equal(page.nodes.get("days-under").textContent, `${seen.first} to ${seen.last}`);
});

/* The regression itself: a page holding the figure and nothing else must
 * still get the figure. */
test("the key figure does not depend on any other element", async () => {
  const page = slots("days");
  await mount(page, { today: "2099-01-01", read: fromFiles });

  assert.notEqual(page.nodes.get("days").textContent, "\u2014", "the figure was left as a dash");
  assert.match(page.nodes.get("days").textContent, /^[\d,]+$/, "the figure is not a count");
});

/* A dash alone cannot be told apart from a count of nothing. */
test("a front door that cannot read the data says so", async () => {
  const page = slots("days", "days-under");
  const refuse = async () => {
    throw new Error("no");
  };
  const seen = await mount(page, { today: "2099-01-01", read: refuse });

  assert.equal(seen.days, 0);
  assert.equal(page.nodes.get("days").textContent, "\u2014");
  assert.equal(page.nodes.get("days-under").textContent, "could not be read just now");
});

/* 404.html is served by the host for any path at any depth, so a relative link
 * in it points somewhere different depending on where the reader was. The
 * local server never serves it, which is why this is checked here and not in a
 * browser. */
test("the not-found page links absolutely, because it is served from anywhere", () => {
  const html = text("404.html");
  const hrefs = [...html.matchAll(/(?:href|src)="([^"]+)"/g)].map((found) => found[1]);
  assert.ok(hrefs.length > 0);
  for (const href of hrefs) {
    assert.ok(href.startsWith("/BTC_pulse/"),
      `404.html links ${href}, which moves with the path it was served for`);
  }
});
