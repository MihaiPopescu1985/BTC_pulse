import test from "node:test";
import assert from "node:assert/strict";
import {
  candleFeatures,
  candidateStarts,
  windowScale,
  median,
  mostSimilar,
  queryWindow,
  describeSearch,
} from "../similar.js";

/** A deterministic series, long enough to clear the history floor. */
function series(days, seed = 1) {
  let state = seed;
  const next = () => {
    state = (state * 1103515245 + 12345) % 2147483648;
    return state / 2147483648;
  };
  const rows = [];
  let close = 100;
  for (let i = 0; i < days; i += 1) {
    const open = close;
    close = open * (0.97 + next() * 0.06);
    const high = Math.max(open, close) * (1 + next() * 0.02);
    const low = Math.min(open, close) * (1 - next() * 0.02);
    const day = new Date(Date.UTC(2015, 0, 1 + i)).toISOString().slice(0, 10);
    rows.push({ date: day, open, high, low, close });
  }
  return rows;
}

const day = (open, high, low, close) => ({ date: "2020-01-01", open, high, low, close });

test("a candle is described by shape, not by price", () => {
  const rows = [day(100, 100, 100, 100), day(100, 110, 90, 104)];
  const f = candleFeatures(rows).slice(8, 16);
  //            range  net  upper  lower            of the range
  assert.equal(f[0], 20 / 100);
  assert.equal(f[1], 4 / 100);
  assert.equal(f[2], 6 / 100);   // high 110 - max(open, close) 104
  assert.equal(f[3], 10 / 100);  // min(open, close) 100 - low 90
  assert.equal(f[4], 6 / 20);
  assert.equal(f[5], 10 / 20);
  assert.equal(f[6], 4 / 20);
  assert.equal(f[7], 1);
});

test("the first day stands in for its missing previous close", () => {
  const f = candleFeatures([day(50, 60, 40, 55)]);
  assert.equal(f[0], 20 / 50, "scaled by its own open");
});

test("a day that did not move produces no division by zero", () => {
  const f = candleFeatures([day(100, 100, 100, 100)]);
  for (let k = 0; k < 8; k += 1) assert.equal(Number.isFinite(f[k]), true, `feature ${k}`);
  assert.equal(f[7], 0, "a flat day has no direction");
});

test("no candidate reaches into the query or past it", () => {
  const starts = candidateStarts(500, 400, 404, 5);
  for (const at of starts) {
    assert.ok(at + 4 < 400, `window at ${at} ends at or after the query`);
  }
});

test("no candidate starts within the exclusion window of the query", () => {
  const starts = candidateStarts(500, 400, 404, 5, 10);
  for (const at of starts) assert.ok(at < 390, `window at ${at} is too close`);
});

test("the exclusion window is the tool's, and is adjustable", () => {
  assert.equal(candidateStarts(500, 400, 404, 5, 0).length, 396);
  assert.equal(candidateStarts(500, 400, 404, 5, 10).length, 390, "the six starting in 390..395 are dropped");
});

test("a position that never varies gets a spread of one, not of zero", () => {
  const features = new Float64Array(4 * 8).fill(3);
  const spread = windowScale(features, [0, 1, 2], 8);
  for (let k = 0; k < 8; k += 1) assert.equal(spread[k], 1);
});

test("the spread is the population deviation of the candidates", () => {
  const features = new Float64Array(3 * 8);
  features[0 * 8] = 1;
  features[1 * 8] = 3;
  features[2 * 8] = 5;
  const spread = windowScale(features, [0, 1, 2], 1);
  assert.ok(Math.abs(spread[0] - Math.sqrt(8 / 3)) < 1e-12);
});

test("the median does not sort its argument in place", () => {
  const values = [3, 1, 2];
  assert.equal(median(values), 2);
  assert.deepEqual(values, [3, 1, 2]);
  assert.equal(median([4, 1, 3, 2]), 2.5);
  assert.equal(median([]), null);
});

test("a window the history does not contain is not answered", () => {
  const rows = series(400);
  assert.deepEqual(mostSimilar(rows, "1999-01-01", "1999-01-05").matches, []);
  assert.equal(mostSimilar(rows, rows[350].date, rows[340].date).tau, null);
});

test("a query too early in the history is refused, and says so", () => {
  const rows = series(400);
  const early = mostSimilar(rows, rows[100].date, rows[104].date);
  assert.equal(early.tau, null);
  assert.equal(early.matches.length, 0);
  assert.equal(early.history, 100, "how short the history was, so it can be told apart");

  const enough = mostSimilar(rows, rows[350].date, rows[354].date);
  assert.ok(enough.candidates > 0, "a query with history behind it is answered");
  assert.equal(enough.history, 350);
});

test("every match is a window that had already finished", () => {
  const rows = series(400);
  const query = rows[350].date;
  const { matches } = mostSimilar(rows, query, rows[354].date, { minSimilarity: 0 });
  assert.ok(matches.length > 0);
  for (const m of matches) assert.ok(m.to < query, `${m.from}..${m.to} is not earlier`);
});

test("matches come back nearest first", () => {
  const rows = series(400);
  const { matches } = mostSimilar(rows, rows[350].date, rows[354].date, { minSimilarity: 0 });
  for (let i = 1; i < matches.length; i += 1) {
    assert.ok(matches[i].distance >= matches[i - 1].distance);
  }
});

test("similarity is exp(-distance / tau) with the tau that is returned", () => {
  const rows = series(400);
  const { tau, matches } = mostSimilar(rows, rows[350].date, rows[354].date, { minSimilarity: 0 });
  for (const m of matches) {
    assert.ok(Math.abs(m.similarity - Math.exp(-m.distance / tau)) < 1e-12);
  }
});

test("the similarity floor is a filter on that same scale", () => {
  const rows = series(400);
  const all = mostSimilar(rows, rows[350].date, rows[354].date, { minSimilarity: 0 });
  const some = mostSimilar(rows, rows[350].date, rows[354].date, { minSimilarity: 0.5 });
  assert.equal(some.tau, all.tau, "the threshold does not move the scale");
  assert.deepEqual(
    some.matches.map((m) => m.from),
    all.matches.filter((m) => m.similarity >= 0.5).map((m) => m.from),
  );
});

test("days after the query cannot change the answer to it", () => {
  // The scale is fitted on the candidates, not on the whole history, so a
  // reader asking about an old window gets the same answer tomorrow. Fit the
  // scale on everything instead and this fails: every distance moves.
  const rows = series(400);
  const before = mostSimilar(rows, rows[350].date, rows[354].date, { minSimilarity: 0 });

  const longer = series(400).concat(series(60, 7));
  const after = mostSimilar(longer, rows[350].date, rows[354].date, { minSimilarity: 0 });

  assert.equal(after.candidates, before.candidates);
  assert.equal(after.tau, before.tau);
  assert.deepEqual(
    after.matches.map((m) => `${m.from} ${m.distance}`),
    before.matches.map((m) => `${m.from} ${m.distance}`),
  );
});

// ---- the window the page asks about ----------------------------------------

test("no day named means the most recent window there is", () => {
  const rows = series(10);
  assert.deepEqual(queryWindow(rows, null, 5), { from: rows[5].date, to: rows[9].date });
  assert.deepEqual(queryWindow(rows, undefined, 5), { from: rows[5].date, to: rows[9].date });
});

test("a day named is the window's last day, not its first", () => {
  const rows = series(10);
  assert.deepEqual(queryWindow(rows, rows[7].date, 3), { from: rows[5].date, to: rows[7].date });
});

test("a window the data cannot cover is no window at all", () => {
  const rows = series(10);
  assert.equal(queryWindow(rows, "1999-01-01", 5), null, "a day not in the data");
  assert.equal(queryWindow(rows, rows[2].date, 5), null, "too few days before it");
  assert.equal(queryWindow(rows, null, 20), null, "longer than the whole history");
  assert.equal(queryWindow(rows, null, 0), null);
  assert.equal(queryWindow(rows, null, 2.5), null);
});

// ---- and what it is told back ----------------------------------------------

const nothing = { tau: null, matches: [], candidates: 0, history: 0 };

test("a history too short says how short, and how short is too short", () => {
  const said = describeSearch({ ...nothing, history: 151 }, { from: "2018-01-15", length: 5 });
  assert.match(said, /151 days/);
  assert.match(said, /at least 300/);
});

test("finding nothing is said to be a fact about the window", () => {
  const said = describeSearch(
    { tau: 20.4, matches: [], candidates: 925, history: 925 },
    { from: "2020-03-13", length: 5 },
  );
  assert.match(said, /925/, "how many were ranked");
  assert.match(said, /20\.40/, "the scale they were ranked on");
  assert.match(said, /unusual, rather than the threshold wrong/);
});

test("a result names the count, the field it came from, and the scale", () => {
  const said = describeSearch(
    { tau: 8.0574, matches: new Array(32).fill({}), candidates: 3370, history: 3380 },
    { from: "2026-11-22", length: 5 },
  );
  assert.match(said, /^32 of the 3,370 5-day windows ending before 2026-11-22 reach 0\.5/);
  assert.match(said, /median distance of 8\.06/, "tau, without which 0.58 means nothing");
});

test("one match is reported in the singular", () => {
  const said = describeSearch(
    { tau: 11.9, matches: [{}], candidates: 141, history: 141 },
    { from: "2018-01-19", length: 5 },
  );
  assert.match(said, /^1 of the 141 5-day windows ending before 2018-01-19 reaches /);
});

test("a long enough history with nothing to compare still says so", () => {
  const said = describeSearch({ ...nothing, history: 900 }, { from: "2020-01-01", length: 5 });
  assert.match(said, /no earlier 5-day window to compare 2020-01-01 against/);
});
