import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync } from "node:fs";

import { anchorFor } from "../catalog-page.js";

/* The catalogue page, which draws `datasets/catalog.json` and writes no
 * sentence of its own.
 *
 * What is tested here is the one thing on it that something else depends on:
 * the fragment that addresses a dataset's panel. The retired `bitcoin-charts`
 * site redirects `daily_price.html` to this page's `#daily_price`, and a
 * redirect that lands at the top of the catalogue is a redirect that has
 * quietly stopped working -- a browser shows a page either way, so nothing
 * complains. */

const catalogue = JSON.parse(
  readFileSync(new URL("../../datasets/catalog.json", import.meta.url), "utf8"),
);

test("a dataset is addressed by the name it already has", () => {
  assert.equal(anchorFor("daily_price.json"), "daily_price");
  assert.equal(anchorFor("daily_amounts.json"), "daily_amounts");
});

test("every published dataset has a usable, distinct anchor", () => {
  const seen = new Set();
  for (const entry of catalogue.datasets) {
    const id = anchorFor(entry.file);
    assert.match(id, /^[a-z][a-z0-9_-]*$/, `${entry.file}: not usable as an id`);
    assert.ok(!seen.has(id), `${id}: two datasets would answer to one address`);
    seen.add(id);
  }
  assert.equal(seen.size, catalogue.datasets.length);
});

/* The three the old site points at by name. If a dataset is ever renamed,
 * this fails and the redirect pages in the other repository are what has to
 * be changed with it. */
test("the anchors the retired site redirects to all exist", () => {
  const anchors = new Set(catalogue.datasets.map((entry) => anchorFor(entry.file)));
  for (const wanted of ["daily_amounts", "daily_price", "daily_tx_size"]) {
    assert.ok(anchors.has(wanted), `nothing on the catalogue answers to #${wanted}`);
  }
});
