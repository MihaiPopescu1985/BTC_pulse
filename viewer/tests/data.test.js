import { test } from "node:test";
import assert from "node:assert/strict";

import {
  DATASETS,
  DataError,
  completeDays,
  coverage,
  isComplete,
  loadPublished,
  readAddresses,
  readCoins, readFees, readAmounts,
  readPrice,
  readTxSize,
  runningDay,
  sourcesFor,
  timeSince,
  timeSinceBrief,
  utcDay,
} from "../data.js";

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
  assert.throws(() => readPrice("nope"), DataError);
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

/* Keyed off DATASETS rather than off a path typed here. A stub that spells the
 * address itself is a second copy of it, free to stay right while the module
 * moves -- which is exactly what happened when the datasets stopped being a
 * fixed number of directories above the page. */
const PAYLOADS = {
  [DATASETS.price]: [
    { timestamp: "2026-12-11", open: 1, high: 2, low: 1, close: 2, volume: 1 },
    { timestamp: "2026-12-12", open: 2, high: 3, low: 2, close: 3, volume: 1 },
    { timestamp: "2026-12-13", open: 3, high: 4, low: 3, close: 4, volume: 1 },
  ],
  [DATASETS.amounts]: {
    "2026-12-11": 10, "2026-12-12": 20, "2026-12-13": 30,
  },
  [DATASETS.txSize]: [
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

/* The same answer in the fewest characters that still give it, for a card
 * where the figure is what the reader came for. Both forms exist because the
 * long one reads in a sentence and the short one does not, and the short one
 * fits under a number and the long one does not. */
test("how long ago, in the fewest characters that say it", () => {
  const now = new Date("2026-12-18T16:00:00Z");
  const since = (when) => timeSinceBrief(new Date(when), now);
  assert.equal(since("2026-12-18T15:59:30Z"), "just now");
  assert.equal(since("2026-12-18T16:00:10Z"), "just now", "a clock a little fast is a clock");
  assert.equal(since("2026-12-18T15:58:20Z"), "1m ago");
  assert.equal(since("2026-12-18T15:20:00Z"), "40m ago");
  assert.equal(since("2026-12-18T14:10:00Z"), "1h ago", "rounded down, as the long form is");
  assert.equal(since("2026-12-18T08:00:00Z"), "8h ago");
  assert.equal(since("2026-12-17T08:00:00Z"), "1d ago");
  assert.equal(since("2026-12-11T16:00:00Z"), "7d ago");
  assert.equal(timeSinceBrief(null, now), null);
  assert.equal(timeSinceBrief(new Date("not a time"), now), null);

  // Both forms cross from one unit to the next on the same second, so a page
  // showing them together never says "an hour ago" beside "59m ago".
  for (const when of [
    "2026-12-18T15:58:30Z", "2026-12-18T15:00:00Z", "2026-12-17T16:00:00Z",
  ]) {
    const long = timeSince(new Date(when), now);
    const brief = timeSinceBrief(new Date(when), now);
    assert.equal(/minute/.test(long), /m ago/.test(brief), when);
    assert.equal(/hour/.test(long), /h ago/.test(brief), when);
    assert.equal(/day/.test(long), /d ago/.test(brief), when);
  }
});

test("loading drops the part-day from every dataset at once", async () => {
  const loaded = await loadPublished({ clock: CLOCK, read: served(PAYLOADS) });
  assert.deepEqual(loaded.price.map((row) => row.date), ["2026-12-11", "2026-12-12"]);
  assert.deepEqual(loaded.amounts.map((row) => row.date), ["2026-12-11", "2026-12-12"]);
  assert.deepEqual(loaded.bands.rows.map((row) => row.date), ["2026-12-10", "2026-12-11", "2026-12-12"]);
  assert.deepEqual(loaded.bands.labels, ["0-0.001 BTC", "1000+ BTC"]);
});

test("the day the page may claim is the earliest of the three last days", async () => {
  const short = { ...PAYLOADS, [DATASETS.txSize]: [
    ["date", "0-0.001 BTC", "1000+ BTC"], ["2026-12-09", 1, 2], ["2026-12-10", 3, 4],
  ] };
  const loaded = await loadPublished({ clock: CLOCK, read: served(short) });
  assert.equal(loaded.coverage.bands.last, "2026-12-10");
  assert.equal(loaded.coverage.price.last, "2026-12-12");
  assert.equal(loaded.coverage.through, "2026-12-10");
});

test("a dataset reaching past today is reported, not silently trimmed", async () => {
  const ahead = { ...PAYLOADS, [DATASETS.amounts]: {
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
  // Not compared with DATASETS.price, which would only say the module agrees
  // with itself. What matters is that the address does not depend on where the
  // page asking for it happens to live.
  assert.ok(!only.paths.price.startsWith("../"), `${only.paths.price} moves with the page`);
  assert.match(only.paths.price, /^[a-z]+:\/\//, `${only.paths.price} should be absolute`);
  assert.match(only.paths.price, /\/datasets\/daily_price\.json$/);
});

test("a commit gives both hosts, the faster one first", () => {
  const sources = sourcesFor("849be5d");
  assert.deepEqual(sources.map((one) => one.host), ["jsDelivr", "raw.githubusercontent"]);
  assert.equal(sources[0].paths.price,
    "https://cdn.jsdelivr.net/gh/MihaiPopescu1985/BTC_pulse@849be5d/datasets/daily_price.json");
  assert.equal(sources[1].paths.txSize,
    "https://raw.githubusercontent.com/MihaiPopescu1985/BTC_pulse/849be5d/datasets/daily_tx_size.json");
});

test("every source names every file", () => {
  for (const source of sourcesFor("849be5d")) {
    // The catalogue among them: a snapshot has to read the catalogue pinned
    // beside it, not today's, or it reports when the live sync last ran as
    // though it were when the snapshot was written.
    assert.deepEqual(Object.keys(source.paths).sort(),
      ["addresses", "amounts", "catalog", "coins", "fees", "forecast", "forecast2", "price", "txSize"]);
  }
});

const pinnedRead = (ok) => async (path) => {
  if (!ok(path)) throw new DataError(`${path}: 404 Not Found`);
  // The pinned path is a host's URL, so the body is found by which file it
  // names rather than by the whole address.
  if (path.includes("catalog.json")) {
    return { json: { generated: "2026-12-12T23:14:07Z" }, modified: null };
  }
  const key = path.includes("daily_price") ? DATASETS.price
    : path.includes("daily_amounts") ? DATASETS.amounts : DATASETS.txSize;
  // A snapshot host answers with a header of its own, about its own cache.
  return { json: PAYLOADS[key], modified: new Date("2026-12-13T09:00:00Z") };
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
    clock: CLOCK, commit: "849be5d", read: pinnedRead(() => true), describing: true,
  });
  assert.deepEqual(loaded.source, {
    host: "jsDelivr",
    commit: "849be5d",
    modified: null,
    // From the catalogue pinned at that commit: when the snapshot was
    // written, which is the honest answer for a frozen copy.
    written: new Date("2026-12-12T23:14:07Z"),
  });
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

/* Eighteen kilobytes nobody reads. An article draws a chart of the datasets
 * and says nothing about when they were written; only the dashboard does, and
 * only it should pay for the catalogue. */
test("the catalogue is read only by a page that is going to say something about it", async () => {
  const asked = [];
  const watching = async (path) => {
    asked.push(String(path));
    return served(PAYLOADS)(path);
  };
  await loadPublished({ clock: CLOCK, read: watching });
  assert.deepEqual(asked.filter((path) => path.includes("catalog")), [],
    "a page that does not say it was not made to fetch it");
});

test("an unpinned load says it came from this site", async () => {
  const loaded = await loadPublished({ clock: CLOCK, read: served(PAYLOADS) });
  assert.deepEqual(loaded.source,
    { host: "this site", commit: null, modified: null, written: null });
});

// ---- the fees ---------------------------------------------------------------

const FEES = [
  { date: "2026-12-11", fees: 0, median_rate: null },
  { date: "2026-12-12", fees: 2.5, median_rate: 0.16 },
  { date: "2026-12-13", fees: 1, median_rate: 0.2 },
];

test("the fees are read as rows, and no median stays apart from zero", () => {
  assert.deepEqual(readFees(FEES)[0], { date: "2026-12-11", fees: 0, medianRate: null });
  assert.deepEqual(readFees(FEES)[1], { date: "2026-12-12", fees: 2.5, medianRate: 0.16 });
});

test("a fees file that cannot be read is named with the row at fault", () => {
  assert.throws(() => readFees({}), /daily_fees\.json must be an array/);
  assert.throws(() => readFees([{ fees: 1, median_rate: 1 }]), /record 0: "undefined" is not a day/);
  assert.throws(() => readFees([{ ...FEES[1], fees: null }]), /2026-12-12: fees is not a number/);
  assert.throws(() => readFees([{ date: "2026-12-12", fees: 1 }]), /median_rate is not a number or null/);
});

test("the fees are fetched only for a page that draws them", async () => {
  const bodies = { ...PAYLOADS, [DATASETS.fees]: FEES };
  const without = await loadPublished({ clock: CLOCK, read: served(PAYLOADS) });
  assert.equal(without.fees, null);

  const loaded = await loadPublished({ clock: CLOCK, read: served(bodies), also: ["fees"] });
  assert.deepEqual(loaded.fees.map((row) => row.date), ["2026-12-11", "2026-12-12"]);
  assert.equal(loaded.running.fees.date, "2026-12-13");
  assert.equal(loaded.coverage.fees.last, "2026-12-12");
});

const refusingFees = (status) => async (path) => {
  if (path.includes("daily_fees")) throw new DataError(`${path}: ${status}`, { status });
  return pinnedRead(() => true)(path);
};

test("a commit without the fees still loads, and any other failure does not pass for it", async () => {
  const old = await loadPublished({
    clock: CLOCK, commit: "849be5d", read: refusingFees(404), also: ["fees"],
  });
  assert.equal(old.fees, null);
  assert.equal(old.coverage.through, "2026-12-12");

  await assert.rejects(() => loadPublished({
    clock: CLOCK, commit: "849be5d", read: refusingFees(503), also: ["fees"],
  }), /daily_fees/);
  await assert.rejects(() => loadPublished({
    clock: CLOCK, read: served(PAYLOADS), also: ["fees"],
  }), /daily_fees/, "today's data always has them");
});

test("the coins are read as counts, and anything else is named", () => {
  const row = { date: "2026-12-12", created: 5, spent: 7 };
  assert.deepEqual(readCoins([row]), [row]);
  assert.throws(() => readCoins({}), /daily_coins\.json must be an array/);
  assert.throws(() => readCoins([{ ...row, date: "12 Dec" }]), /record 0: "12 Dec" is not a day/);
  assert.throws(() => readCoins([{ ...row, spent: 1.5 }]), /2026-12-12: spent is not a count/);
  assert.throws(() => readCoins([{ date: "2026-12-12", spent: 1 }]), /created is not a count/);
});

test("a page gets the datasets it names, each on its own", async () => {
  const coins = [{ date: "2026-12-12", created: 5, spent: 7 }];
  const bodies = { ...PAYLOADS, [DATASETS.fees]: FEES, [DATASETS.coins]: coins };
  const both = await loadPublished({ clock: CLOCK, read: served(bodies), also: ["fees", "coins"] });
  assert.deepEqual(both.coins, coins);
  assert.equal(both.fees.length, 2);

  const one = await loadPublished({ clock: CLOCK, read: served(bodies), also: ["coins"] });
  assert.deepEqual([one.coins, one.fees, one.running.fees], [coins, null, null]);
});

test("the addresses are read as two halves of one row, under the bands of the transactions", () => {
  const labels = ["0-1 BTC", "1+ BTC"];
  const header = ["date", "addresses with 0-1 BTC", "addresses with 1+ BTC",
    "bitcoin in addresses with 0-1 BTC", "bitcoin in addresses with 1+ BTC"];
  const read = (...rows) => readAddresses(rows, undefined, labels);
  assert.deepEqual(read(header, ["2026-12-12", 5, 1, 0.5, 3]),
    [{ date: "2026-12-12", addresses: [5, 1], bitcoin: [0.5, 3] }]);
  assert.throws(() => read(header), /daily_addresses\.json must be a header row/);
  assert.throws(() => readAddresses([header, ["2026-12-12", 5, 1, 0.5, 3]], undefined, ["other"]),
    /the header is not the date and the bands other/);
  assert.throws(() => read(header, ["12 Dec", 5, 1, 0.5, 3]), /row 1: "12 Dec" is not a day/);
  assert.throws(() => read(header, ["2026-12-12", 5, 1, 0.5]), /2026-12-12: expected 4 numbers/);
  assert.throws(() => read(header, ["2026-12-12", 5, 1, null, 3]), /expected 4 numbers/);
});
