import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync } from "node:fs";

/* The catalogue page, as it is served.
 *
 * The page is written offline, beside the data it describes, and committed; it
 * used to be a shell that fetched `datasets/catalog.json` and drew it. That it
 * says what the catalogue says is held where it is written, by regenerating it.
 * What is checked here is what a reader is handed: the addresses other things
 * point at, and that the page states the data without being run.
 */

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const catalogue = JSON.parse(read("../../datasets/catalog.json"));
const page = read("../catalog.html");

/** The page with every script taken out, which is what a reader that runs
 * nothing is left with -- and what an agent reading the HTML is left with. */
const stated = page.replace(/<script[\s\S]*?<\/script>/g, "");

const anchorFor = (file) => file.replace(/\.json$/, "");

test("every published dataset is on the page, at an address of its own", () => {
  const seen = new Set();
  for (const entry of catalogue.datasets) {
    const id = anchorFor(entry.file);
    assert.match(id, /^[a-z][a-z0-9_-]*$/, `${entry.file}: not usable as an id`);
    assert.ok(!seen.has(id), `${id}: two datasets would answer to one address`);
    seen.add(id);
    assert.ok(page.includes(`id="${id}"`), `nothing on the page answers to #${id}`);
  }
  assert.equal(seen.size, catalogue.datasets.length);
});

/* The three the old site points at by name. The retired `bitcoin-charts`
 * redirects `daily_price.html` to `#daily_price`, and a redirect that lands at
 * the top of the catalogue has quietly stopped working: a browser shows a page
 * either way, so nothing complains. */
test("the anchors the retired site redirects to all exist", () => {
  for (const wanted of ["daily_amounts", "daily_price", "daily_tx_size"]) {
    assert.ok(page.includes(`id="${wanted}"`), `nothing answers to #${wanted}`);
  }
});

/* The reason the page stopped being drawn in the browser. A fragment link into
 * a page that is built after it loads lands at the top of it, and the panels
 * had to be scrolled to by hand; a fragment into a page that is already written
 * is the browser's own job. */
test("the page states the data without a line of it being run", () => {
  for (const entry of catalogue.datasets) {
    assert.ok(stated.includes(entry.title), `${entry.file}: no title`);
    assert.ok(stated.includes(entry.meaning), `${entry.file}: no description`);
    assert.ok(stated.includes(entry.urls.live), `${entry.file}: no address`);
    const { days, first_day: first, last_day: last } = entry.coverage;
    const said = `${new Intl.NumberFormat("en-GB").format(days)} days, ${first} to ${last}`;
    assert.ok(stated.includes(said), `${entry.file}: coverage is not stated as "${said}"`);
  }
  assert.ok(stated.includes(catalogue.about));
  assert.ok(stated.includes(catalogue.notable_days_how_chosen));
});

/* A document's script may enrich what the page says and may never say anything
 * of its own. The switch in the header is the whole of what this one does.
 *
 * The JSON-LD blocks are script elements and are not scripts: nothing runs
 * them. They are the same datasets said again in the vocabulary a search
 * engine indexes datasets by, written by `datagen` from the catalogue at the
 * same moment as the prose. What they say is checked where they are written;
 * what is checked here is that they have not brought any code with them. */
test("nothing on the page runs except the theme", () => {
  const opened = [...page.matchAll(/<script\b[^>]*>/g)].map((one) => one[0]);
  const isData = (tag) => tag.includes('type="application/ld+json"');
  assert.equal(opened.filter(isData).length, catalogue.datasets.length,
    "there is not one linked-data block per dataset");
  assert.deepEqual(
    opened.filter((tag) => !isData(tag)).map((tag) => tag.match(/src="([^"]+)"/)?.[1]).sort(),
    ["theme-boot.js", "theme-switch.js"],
    "a script on the page is neither the theme nor data");
  assert.doesNotMatch(page, /<script type="module">/);
});
