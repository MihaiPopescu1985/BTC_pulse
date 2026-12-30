// Loading and parsing the files this page draws from, and checking them before
// anything tries to plot them. A bad file should be reported by name here
// rather than produce an empty chart somewhere further on.

/** The published files, by name. The one place the names are written.
 *
 * Paths are built from these rather than spelled out, because the names are
 * needed from two depths: a viewer page sits in `viewer/` and reaches up,
 * while the site's front door sits at the root and reaches down. Two literal
 * path maps would be two places for a renamed file to be missed.
 */
/** Beside the datasets, and not one of them: it describes them. */
export const CATALOG_FILE = "catalog.json";

export const DATASET_FILES = {
  price: "daily_price.json",
  amounts: "daily_amounts.json",
  txSize: "daily_tx_size.json",
  fees: "daily_fees.json",
  coins: "daily_coins.json",
  addresses: "daily_addresses.json",
  forecast: "daily_range_forecast.json",
  forecast2: "daily_range_forecast_2.json",
};

/** Where the published files are, resolved against this module rather than
 * against whatever page imported it.
 *
 * `../datasets/` was correct for exactly as long as every page lived in
 * `viewer/`. An article's page is moving into its own folder, and a relative
 * path moves with the page while the data does not: from
 * `articles/<slug>/index.html` the old form asks for `articles/datasets/`,
 * which is nothing. Resolving here makes the address a property of where the
 * data is, which is the thing that is actually fixed.
 */
export const DATA_ROOT = new URL("../datasets/", import.meta.url).href;

/** One published file, addressed from anywhere. */
export function datasetUrl(file) {
  return new URL(file, DATA_ROOT).href;
}

/** Those files as any page reaches them. */
export const DATASETS = Object.fromEntries(
  Object.entries(DATASET_FILES).map(([key, file]) => [key, datasetUrl(file)]),
);

/** Where a pinned copy of the datasets can be read from, best first.
 *
 * Both send `access-control-allow-origin: *`, so the origin asking does not
 * matter. Spike 1.1 measured the 600 kB price file cold: jsDelivr 47-154 ms,
 * raw.githubusercontent 553-570 ms. Same bytes, so the fast one goes first and
 * the other is there for the day jsDelivr is not.
 */
/** Written once: every address that names the repository is built from it. */
export const REPO = "MihaiPopescu1985/BTC_pulse";

export const SNAPSHOT_HOSTS = [
  {
    name: "jsDelivr",
    url: (commit, file) => `https://cdn.jsdelivr.net/gh/${REPO}@${commit}/datasets/${file}`,
  },
  {
    name: "raw.githubusercontent",
    url: (commit, file) => `https://raw.githubusercontent.com/${REPO}/${commit}/datasets/${file}`,
  },
];

/**
 * The places to try, in order. Without a commit there is one: this site, which
 * is the only one that has today's data.
 */
export function sourcesFor(commit) {
  if (!commit) {
    return [{
      host: "this site",
      commit: null,
      paths: { ...DATASETS, catalog: datasetUrl(CATALOG_FILE) },
    }];
  }
  return SNAPSHOT_HOSTS.map((host) => ({
    host: host.name,
    commit,
    paths: {
      ...Object.fromEntries(
        Object.entries(DATASET_FILES).map(([key, file]) => [key, host.url(commit, file)]),
      ),
      catalog: host.url(commit, CATALOG_FILE),
    },
  }));
}

const DAY = /^\d{4}-\d{2}-\d{2}$/;

export class DataError extends Error {
  constructor(message, { status = null } = {}) {
    super(message);
    // What the host answered, for a caller that has to tell a file that was
    // never there from one that could not be fetched.
    this.status = status;
    // Without this the console reports a plain "Error", which hides that the
    // file was the problem rather than the code reading it.
    this.name = "DataError";
  }
}

export async function fetchJson(path) {
  return (await fetchDataset(path)).json;
}

/**
 * A file, and when it last changed, which is the one thing a dataset is read
 * for that an article's results are not.
 *
 * The time comes off the response the page is already making, so it costs no
 * request. A page that says only which day its data reaches cannot tell a
 * reader whether that day is yesterday because today is young or because
 * nobody has run the sync in a week; from outside those look the same, and one
 * of them means the page is broken.
 */
export async function fetchDataset(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) {
    throw new DataError(`${path}: ${response.status} ${response.statusText}`,
      { status: response.status });
  }
  const stamped = response.headers?.get?.("last-modified") ?? null;
  const modified = stamped === null ? null : new Date(stamped);
  return {
    json: await response.json(),
    modified: modified !== null && Number.isFinite(modified.getTime()) ? modified : null,
  };
}

export async function fetchText(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) {
    throw new DataError(`${path}: ${response.status} ${response.statusText}`);
  }
  return response.text();
}

/** daily_price.json: one record per day, with OHLC and volume. */
export function readPrice(payload, where = DATASETS.price) {
  if (!Array.isArray(payload)) {
    throw new DataError(`${where} must be an array of daily records.`);
  }
  return payload.map((record, index) => {
    const day = String(record?.timestamp ?? "").slice(0, 10);
    if (!DAY.test(day)) {
      throw new DataError(`${where} record ${index}: "${record?.timestamp}" is not a day.`);
    }
    for (const field of ["open", "high", "low", "close"]) {
      if (!Number.isFinite(Number(record[field]))) {
        throw new DataError(`${where} ${day}: ${field} is not a number.`);
      }
    }
    return {
      date: day,
      open: Number(record.open),
      high: Number(record.high),
      low: Number(record.low),
      close: Number(record.close),
      volume: Number(record.volume ?? 0),
    };
  });
}

/** daily_amounts.json: a day -> total mapping, returned in day order. */
export function readAmounts(payload, where = DATASETS.amounts) {
  if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
    throw new DataError(`${where} must be an object mapping day to total.`);
  }
  const days = Object.keys(payload).sort();
  for (const day of days) {
    if (!DAY.test(day)) throw new DataError(`${where}: "${day}" is not a day.`);
  }
  return days.map((day) => ({ date: day, amount: Number(payload[day]) }));
}

/**
 * daily_tx_size.json: a header row of band labels, then one row per day.
 *
 * @returns {{labels: string[], rows: Array<{date: string, counts: number[]}>}}
 */
export function readTxSize(payload, where = DATASETS.txSize) {
  if (!Array.isArray(payload) || payload.length < 2) {
    throw new DataError(`${where} must be a header row followed by day rows.`);
  }
  const [header, ...rest] = payload;
  if (!Array.isArray(header) || header[0] !== "date") {
    throw new DataError(`${where}: the header must start with "date".`);
  }
  const labels = header.slice(1).map(String);
  const rows = rest.map((row, index) => {
    if (!Array.isArray(row) || row.length !== header.length) {
      throw new DataError(
        `${where} row ${index + 1}: expected ${header.length} values, got ${row?.length}.`,
      );
    }
    const day = String(row[0]).slice(0, 10);
    if (!DAY.test(day)) throw new DataError(`${where} row ${index + 1}: "${row[0]}" is not a day.`);
    return { date: day, counts: row.slice(1).map((value) => Number(value)) };
  });
  return { labels, rows };
}

/**
 * daily_fees.json: one record per day. `medianRate` is null on a day whose
 * blocks held only mining rewards, which is not a day that paid nothing.
 */
export function readFees(payload, where = DATASETS.fees) {
  if (!Array.isArray(payload)) {
    throw new DataError(`${where} must be an array of daily records.`);
  }
  return payload.map((record, index) => {
    const day = record?.date;
    if (!DAY.test(day)) throw new DataError(`${where} record ${index}: "${day}" is not a day.`);
    const { fees, median_rate: medianRate } = record;
    if (!Number.isFinite(fees)) throw new DataError(`${where} ${day}: fees is not a number.`);
    if (medianRate !== null && !Number.isFinite(medianRate)) {
      throw new DataError(`${where} ${day}: median_rate is not a number or null.`);
    }
    return { date: day, fees, medianRate };
  });
}

/** daily_coins.json: how many coins each day created and how many it spent. */
export function readCoins(payload, where = DATASETS.coins) {
  if (!Array.isArray(payload)) {
    throw new DataError(`${where} must be an array of daily records.`);
  }
  return payload.map((record, index) => {
    const day = record?.date;
    if (!DAY.test(day)) throw new DataError(`${where} record ${index}: "${day}" is not a day.`);
    const { created, spent } = record;
    for (const [name, count] of Object.entries({ created, spent })) {
      if (!Number.isInteger(count)) throw new DataError(`${where} ${day}: ${name} is not a count.`);
    }
    return { date: day, created, spent };
  });
}

/**
 * daily_addresses.json: a header row, then one row per day: how many addresses
 * are in each band by what they hold, and how much bitcoin each band holds.
 *
 * `labels` are the bands of the transactions file. They have to be the same
 * ones here, because a page names the lines of both charts by them.
 */
export function readAddresses(payload, where = DATASETS.addresses, labels = []) {
  if (!Array.isArray(payload) || payload.length < 2) {
    throw new DataError(`${where} must be a header row followed by day rows.`);
  }
  const [header, ...rest] = payload;
  const expected = ["date", ...labels.map((label) => `addresses with ${label}`),
    ...labels.map((label) => `bitcoin in addresses with ${label}`)];
  if (JSON.stringify(header) !== JSON.stringify(expected)) {
    throw new DataError(`${where}: the header is not the date and the bands ${labels.join(", ")}, twice.`);
  }
  return rest.map((row, index) => {
    const day = row?.[0];
    if (!DAY.test(day)) throw new DataError(`${where} row ${index + 1}: "${day}" is not a day.`);
    if (row.length !== header.length || !row.slice(1).every(Number.isFinite)) {
      throw new DataError(`${where} ${day}: expected ${header.length - 1} numbers.`);
    }
    const [addresses, bitcoin] = [row.slice(1, 1 + labels.length), row.slice(1 + labels.length)];
    return { date: day, addresses, bitcoin };
  });
}

/**
 * daily_range_forecast.json, and daily_range_forecast_2.json: the chance a fixed
 * rule gave each day, and whether the day then travelled further than usual,
 * which is null until that is known.
 */
export function readForecast(payload, where = DATASETS.forecast) {
  if (!Array.isArray(payload)) {
    throw new DataError(`${where} must be an array of daily records.`);
  }
  return payload.map((record, index) => {
    const day = record?.date;
    if (!DAY.test(day)) throw new DataError(`${where} record ${index}: "${day}" is not a day.`);
    const { chance, further } = record;
    if (!Number.isFinite(chance) || chance < 0 || chance > 1) {
      throw new DataError(`${where} ${day}: chance is not between 0 and 1.`);
    }
    if (further !== null && typeof further !== "boolean") {
      throw new DataError(`${where} ${day}: further is not true, false or null.`);
    }
    return { date: day, chance, further };
  });
}

/** The datasets a page has to ask for by name, and what reads each. */
const ALSO = {
  fees: readFees, coins: readCoins, addresses: readAddresses,
  forecast: readForecast, forecast2: readForecast,
};
/** Those that are not a history, so how far the others reach is not up to them. */
const NO_HISTORY = ["forecast", "forecast2"];

/**
 * The UTC day a clock is in. Everything here is reckoned in UTC because the
 * datasets are: a reader in Bucharest and a reader in Los Angeles must be told
 * the same last day.
 */
export function utcDay(clock = new Date()) {
  return clock.toISOString().slice(0, 10);
}

/**
 * A day is complete only once it is over. The datasets gain rows while the day
 * runs -- blocks arrive, the exchange's candle is still open -- so the newest
 * row is a part of a day.
 *
 * It is drawn, because a page whose newest point is yesterday reads as a page
 * nobody is keeping. It is drawn apart from the days that are over, because an
 * amount two thirds of the way through a day is not a small day, and nothing
 * is computed from it: these are the days that finished, and they are what a
 * window, an average or a comparison is made of.
 */
export function isComplete(day, today) {
  return day < today;
}

/** The rows of complete days, and a count of what was set aside. */
export function completeDays(rows, today, where = "a dataset") {
  const kept = rows.filter((row) => isComplete(row.date, today));
  const dropped = rows.length - kept.length;
  // More than one means the file reaches past today, which is a fault in the
  // file rather than the ordinary part-day. It is dropped and counted, so the
  // page can say so instead of drawing it.
  if (dropped > 1) {
    kept.ahead = dropped - 1;
    kept.where = where;
  }
  return kept;
}

/**
 * How long ago, in the words a reader would use. Rounded down, because an hour
 * and fifty minutes is read as "an hour ago" however it is written, and the
 * time itself is printed beside this for anyone who wants the minute.
 *
 * Null for anything that is not a time, which is what a host that sends no
 * header leaves behind.
 */
export function timeSince(when, now = new Date()) {
  if (!(when instanceof Date) || !Number.isFinite(when.getTime())) return null;
  const seconds = Math.floor((now.getTime() - when.getTime()) / 1000);
  // A clock a few seconds out is a clock, not a file from the future.
  if (seconds < 90) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return minutes === 1 ? "a minute ago" : `${minutes} minutes ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return hours === 1 ? "an hour ago" : `${hours} hours ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "a day ago" : `${days} days ago`;
}

/**
 * The same, in the fewest characters that still say it: `19m ago`, `2h ago`,
 * `3d ago`.
 *
 * For a card, where the figure is what the reader came for and this is the
 * caveat under it. The long form is for a sentence, where "19 minutes ago"
 * reads and "19m ago" does not.
 */
export function timeSinceBrief(when, now = new Date()) {
  if (!(when instanceof Date) || !Number.isFinite(when.getTime())) return null;
  const seconds = Math.floor((now.getTime() - when.getTime()) / 1000);
  if (seconds < 90) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

/**
 * The day that has not finished yet, or null when the newest row is a day that
 * has. Pinned data never has one: those files stopped being written long
 * before the clock that is being read here.
 */
export function runningDay(rows, today) {
  return rows.find((row) => row.date === today) ?? null;
}

/**
 * What a dataset actually holds, which is what a page has to be able to say.
 * Computed by scanning rather than by trusting the order.
 */
export function coverage(rows) {
  if (rows.length === 0) return { first: null, last: null, days: 0 };
  let first = rows[0].date;
  let last = rows[0].date;
  for (const row of rows) {
    if (row.date < first) first = row.date;
    if (row.date > last) last = row.date;
  }
  return { first, last, days: rows.length };
}

/**
 * Everything the dashboard draws, fetched together, with the part-day removed
 * and the coverage reported.
 *
 * `also` names the datasets of `ALSO` this page draws; the others are not
 * fetched and come back null. So does one that a commit is older than: a link
 * pinned before a dataset was published still has to open on everything it was
 * made to show.
 *
 * @param {{clock?: Date, read?: (path: string) => Promise<unknown>}} options
 */
export async function loadPublished({
  clock = new Date(), read = fetchDataset, commit = null, describing = false, also = [],
} = {}) {
  const today = utcDay(clock);

  let payloads = null;
  let catalogue = null;
  let source = null;
  const refused = [];
  for (const candidate of sourcesFor(commit)) {
    try {
      const [onePrice, oneAmounts, oneTxSize, added, described] = await Promise.all([
        read(candidate.paths.price),
        read(candidate.paths.amounts),
        read(candidate.paths.txSize),
        Promise.all(also.map((key) => read(candidate.paths[key]).catch((failure) => {
          if (commit !== null && failure.status === 404) return null;
          throw failure;
        }))),
        // Asked for only by a page that says something about the data as a
        // whole, which is the dashboard. An article draws a chart of the
        // datasets and says nothing about when they were written, and
        // eighteen kilobytes it never reads is eighteen kilobytes.
        //
        // Cannot reject. The catalogue is how a page says when the datasets
        // were written, which is worth having and is not worth a blank page,
        // and a commit pinned from before the field existed answers with a
        // catalogue that simply does not carry one.
        describing
          ? read(candidate.paths.catalog).then((one) => one.json, () => null)
          : null,
      ]);
      payloads = [onePrice, oneAmounts, oneTxSize, ...added];
      catalogue = described;
      source = candidate;
      break;
    } catch (failure) {
      // One host being down is not a reason to show nothing, but every host
      // being down must be said out loud rather than drawn as an empty chart.
      refused.push(`${candidate.host}: ${failure.message}`);
    }
  }
  if (!payloads) throw new DataError(`could not read the datasets. ${refused.join("; ")}`);
  const [price, amounts, txSize, ...added] = payloads.map((one) => one?.json ?? null);
  // When the datasets were actually written, which only they can say.
  //
  // This was read from the `last-modified` header until 2026-12-23, and that
  // was wrong: GitHub Pages stamps every file it serves with the time the
  // site was deployed, so a commit touching one line of CSS made a week-old
  // dataset look minutes old. Checked rather than assumed -- `sitemap.xml`
  // and `index.html`, neither of them changed for days, carried the same
  // second as the datasets. A figure whose whole purpose is telling a live
  // sync from a dead one cannot be reset by anything but the sync.
  //
  // The header is still read and still reported, because when the host last
  // served a new copy is a real thing; it is simply not this one.
  const stampedAt = commit === null
    ? payloads.map((one) => one?.modified).filter(Boolean).map((when) => when.getTime())
    : [];
  const modified = stampedAt.length > 0 ? new Date(Math.max(...stampedAt)) : null;
  const generated = new Date(catalogue?.generated ?? NaN);
  const written = Number.isFinite(generated.getTime()) ? generated : null;

  const bands = readTxSize(txSize);
  const all = {
    price: readPrice(price),
    amounts: readAmounts(amounts),
    bands: bands.rows,
  };
  const present = also.filter((key, index) => added[index] !== null);
  for (const key of present) {
    all[key] = ALSO[key](added[also.indexOf(key)], DATASETS[key], bands.labels);
  }
  const rows = {
    price: completeDays(all.price, today, source.paths.price),
    amounts: completeDays(all.amounts, today, source.paths.amounts),
    bands: completeDays(all.bands, today, source.paths.txSize),
  };
  for (const key of present) rows[key] = completeDays(all[key], today, source.paths[key]);
  // Kept apart from the rows above and never merged into them, so that what is
  // computed is computed from finished days whatever a chart chooses to draw.
  const running = {
    price: runningDay(all.price, today),
    amounts: runningDay(all.amounts, today),
    bands: runningDay(all.bands, today),
  };
  for (const key of Object.keys(ALSO)) running[key] = all[key] ? runningDay(all[key], today) : null;
  const labels = bands.labels;

  const each = Object.fromEntries(
    Object.entries(rows).filter(([key]) => !NO_HISTORY.includes(key))
      .map(([key, kept]) => [key, coverage(kept)]),
  );
  const lasts = Object.values(each).map((one) => one.last);
  const ahead = Object.values(rows).filter((kept) => kept.ahead)
    .map((kept) => `${kept.where} reaches ${kept.ahead} day(s) past ${today}`);

  return {
    price: rows.price,
    amounts: rows.amounts,
    bands: { labels, rows: rows.bands },
    ...Object.fromEntries(Object.keys(ALSO).map((key) => [key, rows[key] ?? null])),
    running,
    source: { host: source.host, commit: source.commit, modified, written },
    coverage: {
      ...each,
      // The day every chart can honestly be drawn through: the earliest of
      // the last days, not the latest.
      through: lasts.every(Boolean) ? lasts.reduce((a, b) => (a < b ? a : b)) : null,
      today,
      issues: ahead,
    },
  };
}
