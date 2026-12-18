import { test } from "node:test";
import assert from "node:assert/strict";

import {
  DataError,
  completeDays,
  coverage,
  isComplete,
  loadPublished,
  parseCsvLine,
  parseFeatureCsv,
  readAmounts,
  readPrice,
  readTxSize,
  runningDay,
  sourcesFor,
  timeSince,
  utcDay,
} from "../data.js";

test("a quoted field keeps its comma", () => {
  assert.deepEqual(parseCsvLine('a,"b,c",d'), ["a", "b,c", "d"]);
});

test("a doubled quote inside a quoted field is one quote", () => {
  assert.deepEqual(parseCsvLine('a,"he said ""hi""",b'), ["a", 'he said "hi"', "b"]);
});

test("an empty trailing field is still a field", () => {
  assert.deepEqual(parseCsvLine("a,b,"), ["a", "b", ""]);
});

const FEATURES = ["date,close,vol", "2024-01-01,100,1.5", "2024-01-02,101,", "2024-01-03,,2.5"].join(
  "\n",
);

test("a feature file becomes dates and series", () => {
  const { dates, series } = parseFeatureCsv(FEATURES, "f.csv");
  assert.deepEqual(dates, ["2024-01-01", "2024-01-02", "2024-01-03"]);
  assert.deepEqual(series.close, [100, 101, null]);
  assert.deepEqual(series.vol, [1.5, null, 2.5]);
});

test("a blank, a dash and a NaN all read as a gap, not as zero", () => {
  // A zero would be plotted as a real value sitting on the axis, which reads as
  // a measurement rather than as missing data.
  const { series } = parseFeatureCsv("date,x\n2024-01-01,\n2024-01-02,-\n2024-01-03,NaN", "f.csv");
  assert.deepEqual(series.x, [null, null, null]);
});

test("a file whose first column is not date is refused", () => {
  assert.throws(() => parseFeatureCsv("day,x\n2024-01-01,1", "f.csv"), {
    name: "DataError",
    message: /first column must be "date"/,
  });
});

test("a repeated column name is refused rather than silently kept once", () => {
  assert.throws(() => parseFeatureCsv("date,x,x\n2024-01-01,1,2", "f.csv"), {
    message: /"x" appears twice/,
  });
});

test("a row whose date is not a day is refused, with the line number", () => {
  assert.throws(() => parseFeatureCsv("date,x\n2024-01-01,1\nlater,2", "f.csv"), {
    message: /line 3: "later"/,
  });
});

test("a header with no rows under it is refused", () => {
  assert.throws(() => parseFeatureCsv("date,x\n", "f.csv"), { message: /no rows/ });
});

test("a timestamp is cut back to its day", () => {
  const { dates } = parseFeatureCsv("date,x\n2024-01-01 00:00:00,1", "f.csv");
  assert.deepEqual(dates, ["2024-01-01"]);
});

test("price records become ordered OHLC rows", () => {
  const rows = readPrice([
    { timestamp: "2024-01-01", open: 1, high: 3, low: 0.5, close: 2, volume: 10 },
  ]);
  assert.deepEqual(rows, [
    { date: "2024-01-01", open: 1, high: 3, low: 0.5, close: 2, volume: 10 },
  ]);
});

test("a price record missing a close is refused and names the day", () => {
  assert.throws(() => readPrice([{ timestamp: "2024-01-01", open: 1, high: 3, low: 1 }]), {
    message: /2024-01-01: close is not a number/,
  });
});

test("amounts come back sorted by day whatever order the object was in", () => {
  const rows = readAmounts({ "2024-01-03": 3, "2024-01-01": 1, "2024-01-02": 2 });
  assert.deepEqual(
    rows.map((row) => row.date),
    ["2024-01-01", "2024-01-02", "2024-01-03"],
  );
});

test("an amounts payload that is an array is refused", () => {
  assert.throws(() => readAmounts([["2024-01-01", 1]]), { message: /mapping day to total/ });
});

test("the band file gives its labels and one row per day", () => {
  const { labels, rows } = readTxSize([
    ["date", "0-0.001", "1000+"],
    ["2024-01-01", 5, 1],
  ]);
  assert.deepEqual(labels, ["0-0.001", "1000+"]);
  assert.deepEqual(rows, [{ date: "2024-01-01", counts: [5, 1] }]);
});

test("a band row of the wrong width is refused, with both widths", () => {
  assert.throws(
    () =>
      readTxSize([
        ["date", "a", "b"],
        ["2024-01-01", 5],
      ]),
    { message: /expected 3 values, got 2/ },
  );
});

test("DataError is what every refusal above throws", () => {
  assert.throws(() => parseFeatureCsv("nope", "f.csv"), DataError);
});

// ---- complete days and coverage ---------------------------------------------

const CLOCK = new Date("2026-12-13T09:15:00Z");

test("the UTC day is read from the clock, not from the local timezone", () => {
  assert.equal(utcDay(new Date("2026-12-13T23:30:00Z")), "2026-12-13");
  assert.equal(utcDay(new Date("2026-12-14T00:30:00Z")), "2026-12-14");
});

test("a day is complete only once it is over", () => {
  assert.equal(isComplete("2026-12-12", "2026-12-13"), true);
  assert.equal(isComplete("2026-12-13", "2026-12-13"), false);
  assert.equal(isComplete("2026-12-14", "2026-12-13"), false);
});

test("the part-day at the end is set aside", () => {
  const rows = [{ date: "2026-12-11" }, { date: "2026-12-12" }, { date: "2026-12-13" }];
  const kept = completeDays(rows, "2026-12-13");
  assert.deepEqual(kept.map((row) => row.date), ["2026-12-11", "2026-12-12"]);
  assert.equal(kept.ahead, undefined);
});

test("a dataset that reaches past today is dropped and counted", () => {
  const rows = [{ date: "2026-12-12" }, { date: "2026-12-13" }, { date: "2026-12-14" }];
  const kept = completeDays(rows, "2026-12-13", "daily_price.json");
  assert.deepEqual(kept.map((row) => row.date), ["2026-12-12"]);
  assert.equal(kept.ahead, 1);
  assert.equal(kept.where, "daily_price.json");
});

test("a dataset already behind today loses nothing", () => {
  const rows = [{ date: "2026-12-10" }, { date: "2026-12-11" }];
  assert.equal(completeDays(rows, "2026-12-13").length, 2);
});

test("coverage is scanned, not assumed from the order", () => {
  const rows = [{ date: "2026-12-05" }, { date: "2026-12-01" }, { date: "2026-12-09" }];
  assert.deepEqual(coverage(rows), { first: "2026-12-01", last: "2026-12-09", days: 3 });
});

test("coverage of nothing is nothing, not a crash", () => {
  assert.deepEqual(coverage([]), { first: null, last: null, days: 0 });
});

const PAYLOADS = {
  "../datasets/daily_price.json": [
    { timestamp: "2026-12-11", open: 1, high: 2, low: 1, close: 2, volume: 1 },
    { timestamp: "2026-12-12", open: 2, high: 3, low: 2, close: 3, volume: 1 },
    { timestamp: "2026-12-13", open: 3, high: 4, low: 3, close: 4, volume: 1 },
  ],
  "../datasets/daily_amounts.json": {
    "2026-12-11": 10, "2026-12-12": 20, "2026-12-13": 30,
  },
  "../datasets/daily_tx_size.json": [
    ["date", "0-0.001 BTC", "1000+ BTC"],
    ["2026-12-10", 1, 2],
    ["2026-12-11", 3, 4],
    ["2026-12-12", 5, 6],
  ],
};

/** A read of the datasets: the body, and when the file holding it last
 * changed, which is the pair `loadPublished` asks its reader for. */
const served = (bodies, modified = null) => async (path) => {
  const json = bodies[path];
  if (json === undefined) throw new DataError(`${path}: 404 Not Found`);
  return { json, modified };
};

test("the day still being written is found, and only when there is one", () => {
  const rows = [{ date: "2026-12-11" }, { date: "2026-12-12" }, { date: "2026-12-13" }];
  assert.deepEqual(runningDay(rows, "2026-12-13"), { date: "2026-12-13" });
  assert.equal(runningDay(rows, "2026-12-14"), null, "a dataset a day behind has none");
  assert.equal(runningDay([], "2026-12-13"), null);
});

// Which day the data reaches is not the same question as whether anybody is
// still feeding it: a page read an hour into a young day and a page whose sync
// stopped a week ago both end on a day that is not today.
test("how long ago, in the words a reader would use", () => {
  const now = new Date("2026-12-18T16:00:00Z");
  const since = (when) => timeSince(new Date(when), now);
  assert.equal(since("2026-12-18T15:59:30Z"), "just now");
  assert.equal(since("2026-12-18T16:00:10Z"), "just now", "a clock a little fast is a clock");
  assert.equal(since("2026-12-18T15:58:20Z"), "a minute ago");
  assert.equal(since("2026-12-18T15:20:00Z"), "40 minutes ago");
  assert.equal(since("2026-12-18T14:10:00Z"), "an hour ago", "and not 110 minutes");
  assert.equal(since("2026-12-18T08:00:00Z"), "8 hours ago");
  assert.equal(since("2026-12-17T08:00:00Z"), "a day ago");
  assert.equal(since("2026-12-11T16:00:00Z"), "7 days ago");
  // A host that sends no header leaves nothing behind, and nothing is said.
  assert.equal(timeSince(null, now), null);
  assert.equal(timeSince(new Date("not a time"), now), null);
});

test("loading drops the part-day from every dataset at once", async () => {
  const loaded = await loadPublished({ clock: CLOCK, read: served(PAYLOADS) });
  assert.deepEqual(loaded.price.map((row) => row.date), ["2026-12-11", "2026-12-12"]);
  assert.deepEqual(loaded.amounts.map((row) => row.date), ["2026-12-11", "2026-12-12"]);
  assert.deepEqual(loaded.bands.rows.map((row) => row.date), ["2026-12-10", "2026-12-11", "2026-12-12"]);
  assert.deepEqual(loaded.bands.labels, ["0-0.001 BTC", "1000+ BTC"]);
});

test("the day the page may claim is the earliest of the three last days", async () => {
  const short = { ...PAYLOADS, "../datasets/daily_tx_size.json": [
    ["date", "0-0.001 BTC", "1000+ BTC"], ["2026-12-09", 1, 2], ["2026-12-10", 3, 4],
  ] };
  const loaded = await loadPublished({ clock: CLOCK, read: served(short) });
  assert.equal(loaded.coverage.bands.last, "2026-12-10");
  assert.equal(loaded.coverage.price.last, "2026-12-12");
  assert.equal(loaded.coverage.through, "2026-12-10");
});

test("a dataset reaching past today is reported, not silently trimmed", async () => {
  const ahead = { ...PAYLOADS, "../datasets/daily_amounts.json": {
    "2026-12-12": 20, "2026-12-13": 30, "2026-12-14": 40,
  } };
  const loaded = await loadPublished({ clock: CLOCK, read: served(ahead) });
  assert.equal(loaded.coverage.issues.length, 1);
  assert.match(loaded.coverage.issues[0], /daily_amounts\.json reaches 1 day\(s\) past 2026-12-13/);
});

test("coverage counts the days that survived, not the rows in the file", async () => {
  const loaded = await loadPublished({ clock: CLOCK, read: served(PAYLOADS) });
  assert.equal(loaded.coverage.price.days, 2);
  assert.equal(loaded.coverage.price.first, "2026-12-11");
  assert.equal(loaded.coverage.today, "2026-12-13");
  assert.deepEqual(loaded.coverage.issues, []);
});

// ---- pinned snapshots -------------------------------------------------------

test("without a commit there is one source, and it is this site", () => {
  const [only, ...rest] = sourcesFor(null);
  assert.deepEqual(rest, []);
  assert.equal(only.host, "this site");
  assert.equal(only.commit, null);
  assert.equal(only.paths.price, "../datasets/daily_price.json");
});

test("a commit gives both hosts, the faster one first", () => {
  const sources = sourcesFor("849be5d");
  assert.deepEqual(sources.map((one) => one.host), ["jsDelivr", "raw.githubusercontent"]);
  assert.equal(sources[0].paths.price,
    "https://cdn.jsdelivr.net/gh/MihaiPopescu1985/BTC_pulse@849be5d/datasets/daily_price.json");
  assert.equal(sources[1].paths.txSize,
    "https://raw.githubusercontent.com/MihaiPopescu1985/BTC_pulse/849be5d/datasets/daily_tx_size.json");
});

test("every source names all three files", () => {
  for (const source of sourcesFor("849be5d")) {
    assert.deepEqual(Object.keys(source.paths).sort(), ["amounts", "price", "txSize"]);
  }
});

const pinnedRead = (ok) => async (path) => {
  if (!ok(path)) throw new DataError(`${path}: 404 Not Found`);
  const key = path.includes("daily_price") ? "daily_price"
    : path.includes("daily_amounts") ? "daily_amounts" : "daily_tx_size";
  // A snapshot host answers with a header of its own, about its own cache.
  return { json: PAYLOADS[`../datasets/${key}.json`], modified: new Date("2026-12-13T09:00:00Z") };
};

test("the newest of the three files is when the datasets were last written", async () => {
  const stamps = [
    new Date("2026-12-13T09:00:00Z"),
    new Date("2026-12-13T09:04:00Z"),
    new Date("2026-12-13T09:02:00Z"),
  ];
  let nth = 0;
  const loaded = await loadPublished({
    clock: CLOCK,
    read: async (path) => ({ json: PAYLOADS[path], modified: stamps[nth++] }),
  });
  assert.equal(loaded.source.modified.toISOString(), "2026-12-13T09:04:00.000Z",
    "a sync writes all three, and the last one written is when it finished");
});

// A snapshot is served from a commit by a cache that did not write it. What
// that cache says about its own copy is not when anybody synchronised data.
test("a pinned load reports no write time, whatever its host claims", async () => {
  const loaded = await loadPublished({
    clock: CLOCK, commit: "849be5d", read: pinnedRead(() => true),
  });
  assert.equal(loaded.source.modified, null);
});

test("a pinned load reports the commit it read", async () => {
  const loaded = await loadPublished({
    clock: CLOCK, commit: "849be5d", read: pinnedRead(() => true),
  });
  assert.deepEqual(loaded.source, { host: "jsDelivr", commit: "849be5d", modified: null });
  assert.equal(loaded.coverage.through, "2026-12-12");
});

test("the second host is tried when the first will not answer", async () => {
  const loaded = await loadPublished({
    clock: CLOCK, commit: "849be5d",
    read: pinnedRead((path) => !path.includes("jsdelivr")),
  });
  assert.equal(loaded.source.host, "raw.githubusercontent");
});

test("every host failing is said out loud, not drawn as an empty chart", async () => {
  await assert.rejects(
    () => loadPublished({ clock: CLOCK, commit: "849be5d", read: pinnedRead(() => false) }),
    (error) => {
      assert.equal(error.name, "DataError");
      assert.match(error.message, /could not read the datasets/);
      assert.match(error.message, /jsDelivr:/);
      assert.match(error.message, /raw\.githubusercontent:/);
      return true;
    });
});

test("an unpinned load says it came from this site", async () => {
  const loaded = await loadPublished({ clock: CLOCK, read: served(PAYLOADS) });
  assert.deepEqual(loaded.source, { host: "this site", commit: null, modified: null });
});
