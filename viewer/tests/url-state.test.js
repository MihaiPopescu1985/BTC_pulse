import { test } from "node:test";
import assert from "node:assert/strict";

import {
  DEFAULT_CHARTS, DEFAULTS, EXPLORER, EXPLORER_DEFAULTS, QUERY_LENGTHS,
  readState, sameState, writeSearch,
} from "../url-state.js";

const KNOWN = ["price", "amounts", "bands", "addresses", "fees", "coins", "explore"];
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
  { ...base, addresses: "bitcoin" },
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
  assert.equal(writeSearch(scrambled.state), "?from=2025-01-01&to=2025-12-31&charts=bands,price");
});

test("a link spells a comma as a comma, and reads one either way", () => {
  // URLSearchParams escapes it. A link is for reading as well as for
  // following, and thirteen series spelled with thirteen %2C in them is not
  // something a reader can check against what is on their screen.
  assert.equal(writeSearch({ ...base, charts: ["bands", "price"] }), "?charts=bands,price");
  assert.deepEqual(readState("?charts=bands%2Cprice", { known: KNOWN }).state.charts,
    ["bands", "price"]);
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
  const state = { ...DEFAULTS, from: "2020-01-15", to: "2021-03-03", charts: ["bands"], data: "849be5d" };
  assert.deepEqual(readState(writeSearch(state), { known: KNOWN }).state, state);
});

// ---- the window the similarity search asks about ---------------------------

test("the query window defaults to the most recent one, named by nothing", () => {
  const { state } = readState("");
  assert.equal(state.q, null, "null, so the link does not go stale once a day");
  assert.equal(state.qlen, 5);
  assert.equal(writeSearch({ ...DEFAULTS }), "", "and leaves no trace in the link");
});

test("a query day and a length are read back and written out", () => {
  const { state, issues } = readState("?q=2026-11-22&qlen=10");
  assert.equal(state.q, "2026-11-22");
  assert.equal(state.qlen, 10);
  assert.deepEqual(issues, []);
  assert.equal(writeSearch(state), "?q=2026-11-22&qlen=10");
});

test("a query day is a day, and a bad one is reported and dropped", () => {
  const { state, issues } = readState("?q=2026-02-30");
  assert.equal(state.q, null);
  assert.deepEqual(issues, ['q: "2026-02-30" is not a day (YYYY-MM-DD)']);
});

test("a length outside the offered ones is reported and dropped", () => {
  for (const bad of ["1", "7", "0", "-5", "5x", "", "1e1"]) {
    const { state, issues } = readState(`?qlen=${bad}`);
    assert.equal(state.qlen, 5, `qlen=${bad} should fall back`);
    assert.equal(issues.length, 1, `qlen=${bad} should be reported`);
  }
  for (const good of QUERY_LENGTHS) {
    const { state, issues } = readState(`?qlen=${good}`);
    assert.equal(state.qlen, good);
    assert.deepEqual(issues, []);
  }
});

test("a padded length is the number it spells", () => {
  const { state, issues } = readState("?qlen=05");
  assert.equal(state.qlen, 5);
  assert.deepEqual(issues, []);
});

test("the query window is not the period, and neither moves the other", () => {
  const { state } = readState("?from=2020-01-01&to=2026-01-01&q=2026-11-22");
  assert.equal(state.from, "2020-01-01");
  assert.equal(state.to, "2026-01-01");
  assert.equal(state.q, "2026-11-22", "a query day outside the period is still the query");
  assert.equal(
    writeSearch(state),
    "?from=2020-01-01&to=2026-01-01&q=2026-11-22",
    "and the period keeps its place at the front of the link",
  );
});

test("the query keys are known, so they are not reported as strays", () => {
  const { issues } = readState("?q=2026-11-22&qlen=20");
  assert.deepEqual(issues, []);
  assert.deepEqual(readState("?qq=1").issues, ['unknown parameter "qq"']);
});

test("two links naming the same query are the same state", () => {
  assert.equal(sameState(readState("?qlen=05").state, readState("?qlen=5").state), true);
  assert.equal(sameState(readState("?qlen=5").state, readState("?qlen=10").state), false);
});

/* The explorer's own parameters. It shows any of about a hundred series rather
 * than three named charts, so what it holds is a list of names, a layout and
 * two overlays -- and none of the dashboard's. A page's shape is what decides
 * which parameters exist, so a link written for one page is read as a link
 * with strays on the other, which is what it is. */

const EXPLORED = { shape: EXPLORER };
const explorerBase = { ...EXPLORER_DEFAULTS };

test("a bare explorer link leaves it to the page to choose what to draw", () => {
  const { state, issues } = readState("", EXPLORED);
  assert.deepEqual(issues, []);
  assert.deepEqual(state, explorerBase);
  assert.equal(state.series, null, "null is the page's choice, not nothing");
});

test("the explorer has its own parameters, and the dashboard's are strays on it", () => {
  // The scale is on both, and means something slightly different on each: here
  // it is what the reader would like, and a chart of a signed series cannot
  // honour it.
  const { issues } = readState("?charts=price&qlen=5&scale=log", EXPLORED);
  assert.deepEqual(issues, [
    'unknown parameter "charts"',
    'unknown parameter "qlen"',
  ]);
});

test("the series a link names are read back in the order it names them", () => {
  const { state } = readState("?series=daily_amount,close", EXPLORED);
  assert.deepEqual(state.series, ["daily_amount", "close"]);
});

test("a series name is taken as written, because nothing here knows the table", () => {
  // The names are worked out in the browser from files this module never
  // reads, and the table does not exist when the link does. So an unknown name
  // is not an error here; the page says which ones it could not find.
  const { state, issues } = readState("?series=not_a_series", EXPLORED);
  assert.deepEqual(state.series, ["not_a_series"]);
  assert.deepEqual(issues, []);
});

test("a series named twice is drawn once, in the place it first appeared", () => {
  const { state } = readState("?series=close,daily_amount,close", EXPLORED);
  assert.deepEqual(state.series, ["close", "daily_amount"]);
});

test("picking nothing is a state a link can say", () => {
  // Unlike an empty chart list, which would be a dashboard with no charts at
  // all: an explorer with nothing picked is a page the reader can see.
  const { state, issues } = readState("?series=", EXPLORED);
  assert.deepEqual(state.series, []);
  assert.deepEqual(issues, []);
  assert.equal(writeSearch({ ...explorerBase, series: [] }, EXPLORED), "?series=");
});

test("an explorer state round-trips, series order and all", () => {
  const state = {
    from: "2020-01-01",
    to: "2024-12-31",
    series: ["candles", "ONCHAIN_TX_SMALL"],
    layout: "stacked",
    swings: false,
    pivots: true,
    data: "a".repeat(7),
    scale: "linear",
    past: true,
  };
  const search = writeSearch(state, EXPLORED);
  assert.deepEqual(readState(search, EXPLORED).state, state);
  assert.equal(writeSearch(readState(search, EXPLORED).state, EXPLORED), search);
});

test("the layout is overlaid or stacked, and anything else is said out loud", () => {
  const { state, issues } = readState("?layout=grid", EXPLORED);
  assert.equal(state.layout, "overlay");
  assert.deepEqual(issues, ['layout: "grid" is not overlay or stacked']);
});

test("the overlays travel as on and off, and only when they are not the default", () => {
  const { state } = readState("?swings=off&pivots=on", EXPLORED);
  assert.equal(state.swings, false);
  assert.equal(state.pivots, true);
  assert.equal(writeSearch(state, EXPLORED), "?swings=off&pivots=on");
  assert.equal(writeSearch({ ...explorerBase, swings: true, pivots: false }, EXPLORED), "");
});

test("an overlay that is neither on nor off keeps its default and is reported", () => {
  const { state, issues } = readState("?swings=yes", EXPLORED);
  assert.equal(state.swings, true);
  assert.deepEqual(issues, ['swings: "yes" is not on or off']);
});

test("both pages read a day and a commit the same way, because one reader does", () => {
  const { state, issues } = readState("?from=2020-02-30&data=nope", EXPLORED);
  assert.equal(state.from, null);
  assert.equal(state.data, null);
  assert.deepEqual(issues, [
    'from: "2020-02-30" is not a day (YYYY-MM-DD)',
    'data: "nope" is not a commit',
  ]);
});
