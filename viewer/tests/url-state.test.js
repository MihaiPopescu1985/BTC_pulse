import { test } from "node:test";
import assert from "node:assert/strict";

import { DEFAULT_CHARTS, DEFAULTS, readState, sameState, writeSearch } from "../url-state.js";

const KNOWN = ["price", "amounts", "bands", "explore"];
const SHA_FULL = "849be5d4b0a0fb7848d166d35c50f06ffd31ebef";

test("an empty query is the default view", () => {
  const { state, issues } = readState("");
  assert.deepEqual(state, { ...DEFAULTS, charts: DEFAULT_CHARTS });
  assert.deepEqual(issues, []);
});

test("a period and a chart order are read back", () => {
  const { state } = readState("?from=2025-01-01&to=2025-12-31&charts=bands,price", { known: KNOWN });
  assert.deepEqual(state,
    { ...DEFAULTS, from: "2025-01-01", to: "2025-12-31", charts: ["bands", "price"] });
});

test("the query may arrive with or without its question mark, or as a whole link", () => {
  const expected = { ...DEFAULTS, charts: DEFAULT_CHARTS, from: "2025-01-01" };
  for (const input of [
    "?from=2025-01-01",
    "from=2025-01-01",
    "https://example.test/BTC_pulse/viewer/?from=2025-01-01",
    new URLSearchParams({ from: "2025-01-01" }),
  ]) {
    assert.deepEqual(readState(input).state, expected, `failed for ${input}`);
  }
});

// ------------------------------------------------------------- the round trip

const base = { ...DEFAULTS, charts: DEFAULT_CHARTS };
const STATES = [
  { ...base },
  { ...base, from: "2020-02-29" },
  { ...base, to: "2026-12-11" },
  { ...base, from: "2017-08-17", to: "2026-12-11" },
  { ...base, charts: ["bands"] },
  { ...base, from: "2025-06-01", to: "2025-06-30", charts: ["amounts", "price"] },
  { ...base, scale: "linear" },
  { ...base, from: "2025-06-01", charts: ["price"], scale: "linear" },
  { ...base, data: "849be5d" },
  { ...base, from: "2020-01-15", to: "2021-03-03", charts: ["bands"], data: SHA_FULL },
];

test("state to URL to state returns the same state", () => {
  for (const state of STATES) {
    const back = readState(writeSearch(state), { known: KNOWN });
    assert.deepEqual(back.state, state, `round trip changed ${JSON.stringify(state)}`);
    assert.deepEqual(back.issues, [], `round trip complained about ${JSON.stringify(state)}`);
  }
});

test("the URL a state produces is stable, so two links can be compared", () => {
  for (const state of STATES) {
    const once = writeSearch(state);
    assert.equal(writeSearch(readState(once, { known: KNOWN }).state), once);
  }
});

test("parameters are always written in the same order, whatever order they arrived in", () => {
  const scrambled = readState("?charts=bands,price&to=2025-12-31&from=2025-01-01", { known: KNOWN });
  assert.equal(writeSearch(scrambled.state), "?from=2025-01-01&to=2025-12-31&charts=bands%2Cprice");
});

test("the default view has an empty query rather than a spelled-out one", () => {
  // Otherwise every visit rewrites the address bar into a link that says
  // nothing, and "Copy link" hands over noise.
  assert.equal(writeSearch({ from: null, to: null, charts: DEFAULT_CHARTS }), "");
});

test("a chart list equal to the default is left out, even when written explicitly", () => {
  const { state } = readState(`?charts=${DEFAULT_CHARTS.join(",")}`, { known: KNOWN });
  assert.equal(writeSearch(state), "");
});

test("two states that differ only in what was left at its default are the same state", () => {
  assert.ok(sameState({ from: "2025-01-01" }, { from: "2025-01-01", to: null, charts: DEFAULT_CHARTS }));
  assert.ok(!sameState({ from: "2025-01-01" }, { from: "2025-01-02" }));
});

// --------------------------------------------------------- hand-edited links

test("a day that is not a day is reported and the default kept", () => {
  const { state, issues } = readState("?from=yesterday");
  assert.equal(state.from, null);
  assert.match(issues[0], /from: "yesterday" is not a day/);
});

test("a date the calendar does not have is refused", () => {
  // The pattern matches it; only parsing it back catches the rollover.
  const { state, issues } = readState("?from=2026-02-30");
  assert.equal(state.from, null);
  assert.equal(issues.length, 1);
});

test("a reversed range drops both ends rather than guessing which is wrong", () => {
  const { state, issues } = readState("?from=2026-01-01&to=2025-01-01");
  assert.deepEqual([state.from, state.to], [null, null]);
  assert.match(issues[0], /is after to/);
});

test("a chart that does not exist is dropped and named", () => {
  const { state, issues } = readState("?charts=price,nope", { known: KNOWN });
  assert.deepEqual(state.charts, ["price"]);
  assert.match(issues[0], /"nope" is not a chart/);
});

test("a repeated chart is kept once, in the place it first appeared", () => {
  const { state } = readState("?charts=bands,price,bands", { known: KNOWN });
  assert.deepEqual(state.charts, ["bands", "price"]);
});

test("a chart list with nothing usable in it falls back to the default view", () => {
  const { state, issues } = readState("?charts=nope,alsonope", { known: KNOWN });
  assert.deepEqual(state.charts, DEFAULT_CHARTS);
  assert.equal(issues.length, 2);
});

test("an empty chart list is reported rather than drawing nothing", () => {
  const { state, issues } = readState("?charts=", { known: KNOWN });
  assert.deepEqual(state.charts, DEFAULT_CHARTS);
  assert.match(issues[0], /charts is empty/);
});

test("a mistyped parameter name is reported, not silently ignored", () => {
  // "form=2025-01-01" would otherwise show the default range and look correct.
  const { issues } = readState("?form=2025-01-01");
  assert.match(issues[0], /unknown parameter "form"/);
});

test("surrounding spaces in a pasted link are tolerated", () => {
  const { state, issues } = readState("?from=%202025-01-01%20&charts=%20price%20,bands", { known: KNOWN });
  assert.equal(state.from, "2025-01-01");
  assert.deepEqual(state.charts, ["price", "bands"]);
  assert.deepEqual(issues, []);
});

test("the chart list the caller knows about is what gets accepted", () => {
  // The module does not know the dashboard; it is told.
  const { state } = readState("?charts=explore", { known: KNOWN });
  assert.deepEqual(state.charts, ["explore"]);
  assert.deepEqual(readState("?charts=explore").state.charts, DEFAULT_CHARTS);
});

// ---- scale ------------------------------------------------------------------

test("the scale defaults to log, because both series span orders of magnitude", () => {
  assert.equal(readState("").state.scale, "log");
  assert.equal(DEFAULTS.scale, "log");
});

test("a scale in the link is read", () => {
  assert.equal(readState("?scale=linear").state.scale, "linear");
  assert.equal(readState("?scale=log").state.scale, "log");
});

test("a scale that is neither falls back and says so", () => {
  const { state, issues } = readState("?scale=logarithmic");
  assert.equal(state.scale, "log");
  assert.match(issues[0], /scale: "logarithmic" is not log or linear/);
});

test("the default scale is left out of the link", () => {
  assert.equal(writeSearch({ from: null, to: null, charts: DEFAULT_CHARTS, scale: "log" }), "");
  assert.equal(
    writeSearch({ from: null, to: null, charts: DEFAULT_CHARTS, scale: "linear" }),
    "?scale=linear");
});

test("scale is written after charts, so two equal states spell the same", () => {
  assert.equal(
    writeSearch({ from: "2025-01-01", to: null, charts: ["bands"], scale: "linear" }),
    "?from=2025-01-01&charts=bands&scale=linear");
});

test("a state with a scale round-trips", () => {
  for (const scale of ["log", "linear"]) {
    for (const charts of [["price"], ["bands", "price"], DEFAULT_CHARTS]) {
      const state = { ...DEFAULTS, from: "2024-02-29", to: "2026-12-13", charts, scale };
      assert.deepEqual(readState(writeSearch(state)).state, state);
    }
  }
});

// ---- pinned data ------------------------------------------------------------

const SHA = SHA_FULL;

test("by default the data is whatever is published now", () => {
  assert.equal(readState("").state.data, null);
});

test("a commit in the link pins the data", () => {
  assert.equal(readState(`?data=${SHA}`).state.data, SHA);
  assert.equal(readState("?data=849be5d").state.data, "849be5d");
});

test("a commit is accepted in either case and kept in one", () => {
  assert.equal(readState("?data=849BE5D").state.data, "849be5d");
});

test("something that is not a commit is refused and said so", () => {
  for (const bad of ["main", "849be5", "zzzzzzz", "849be5d4b0a0fb7848d166d35c50f06ffd31ebefa"]) {
    const { state, issues } = readState(`?data=${bad}`);
    assert.equal(state.data, null, `accepted ${bad}`);
    assert.match(issues[0], /is not a commit/);
  }
});

test("a pinned link round-trips, and an unpinned one says nothing", () => {
  assert.equal(writeSearch({ ...DEFAULTS, data: SHA }), `?data=${SHA}`);
  assert.equal(writeSearch({ ...DEFAULTS, data: null }), "");
  const state = { from: "2020-01-15", to: "2021-03-03", charts: ["bands"], scale: "log", data: "849be5d" };
  assert.deepEqual(readState(writeSearch(state), { known: KNOWN }).state, state);
});
