import { test } from "node:test";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

import { tableFrom } from "../features/table.js";
import { loadPublished } from "../data.js";
import { explorerLink } from "../moved.js";
import { CHARTS, EXPLORER, readState } from "../url-state.js";

const link = (search) => explorerLink(readState(search, { known: CHARTS }).state);
const opened = (search) => readState(link(search), { shape: EXPLORER });

test("every chart that left is drawn by series the explorer has", async () => {
  const read = async (path) => ({
    json: JSON.parse(readFileSync(new URL(`../../datasets/${path.split("/").pop()}`, import.meta.url), "utf8")),
  });
  const { series } = tableFrom(await loadPublished({ read, also: ["fees", "coins", "addresses"] }));
  const asked = CHARTS.filter((id) => id !== "price").map((id) => `?charts=${id}`);
  for (const search of [...asked, "?charts=addresses&addresses=bitcoin"]) {
    const { state, issues } = opened(search);
    assert.deepEqual(issues, [], search);
    assert.ok(state.series.length > 0, search);
    for (const name of state.series) assert.ok(name in series, `${search}: no series "${name}"`);
  }
});

test("the period, the scale and the commit go along", () => {
  const { state } = opened("?from=2017-01-02&to=2026-12-20&charts=fees,coins&scale=linear&data=dafff30");
  assert.deepEqual([state.from, state.to, state.scale, state.data],
    ["2017-01-02", "2026-12-20", "linear", "dafff30"]);
  assert.deepEqual(state.series, ["median_fee_rate", "coins_created", "coins_spent"]);
  assert.equal(state.layout, "overlay");
});

test("the price goes along only where the link names it", () => {
  assert.deepEqual(opened("?charts=price,amounts").state.series, ["candles", "daily_amount"]);
  assert.deepEqual(opened("?addresses=bitcoin").state.series[0], "bitcoin in addresses with 0-0.001 BTC");
  assert.equal(opened("?addresses=bitcoin").state.series.length, 8);
});

test("more than two charts are drawn apart, since a picture has two sides", () => {
  assert.equal(opened("?charts=price,amounts,fees").state.layout, "stacked");
});

test("the dashboard keeps the links it can answer", () => {
  for (const search of ["", "?charts=price", "?data=dafff30", "?charts=nope", "?scale=linear",
    "?charts=bands&q=2026-11-22", "?charts=bands&qlen=10"]) {
    assert.equal(link(search), null, search);
  }
});
