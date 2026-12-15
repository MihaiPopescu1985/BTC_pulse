import test from "node:test";
import assert from "node:assert/strict";

import { compact, echartsReady } from "../plots.js";

test("an axis label is short enough to be one", () => {
  assert.equal(compact(0.5), "0.5");
  assert.equal(compact(999), "999");
  assert.equal(compact(1234), "1.2k");
  assert.equal(compact(45_600_000), "45.6M");
  assert.equal(compact(2_300_000_000), "2.3B");
});

test("the chart library already on the page is not fetched again", async () => {
  // The dashboard loads it with a script tag, because every one of its charts
  // is a chart.
  const asked = [];
  globalThis.echarts = { init: () => {} };
  globalThis.document = { createElement: () => { asked.push("made"); return {}; } };
  assert.equal(await echartsReady(), globalThis.echarts);
  assert.deepEqual(asked, []);
});

test("and is fetched once when it is not", async () => {
  delete globalThis.echarts;
  const tags = [];
  globalThis.document = {
    createElement: () => {
      const tag = { listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; } };
      tags.push(tag);
      return tag;
    },
    body: { appendChild() {} },
  };
  const ready = echartsReady("lib/echarts.min.js");
  assert.equal(tags.length, 1);
  assert.equal(tags[0].src, "lib/echarts.min.js");
  globalThis.echarts = { init: () => {} };
  tags[0].listeners.load();
  assert.equal(await ready, globalThis.echarts);
});

test("a library that will not load is a failure the page can report", async () => {
  delete globalThis.echarts;
  const tags = [];
  globalThis.document = {
    createElement: () => {
      const tag = { listeners: {}, addEventListener(name, fn) { this.listeners[name] = fn; } };
      tags.push(tag);
      return tag;
    },
    body: { appendChild() {} },
  };
  const ready = echartsReady("lib/nothing.js");
  tags[0].listeners.error();
  await assert.rejects(ready, /lib\/nothing.js could not be loaded/);
});
