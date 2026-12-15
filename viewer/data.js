// Loading and parsing the files this page draws from, and checking them before
// anything tries to plot them. A bad file should be reported by name here
// rather than produce an empty chart somewhere further on.

export const DATASETS = {
  price: "../datasets/daily_price.json",
  amounts: "../datasets/daily_amounts.json",
  txSize: "../datasets/daily_tx_size.json",
};

const FILES = {
  price: "daily_price.json",
  amounts: "daily_amounts.json",
  txSize: "daily_tx_size.json",
};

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
  if (!commit) return [{ host: "this site", commit: null, paths: { ...DATASETS } }];
  return SNAPSHOT_HOSTS.map((host) => ({
    host: host.name,
    commit,
    paths: Object.fromEntries(
      Object.entries(FILES).map(([key, file]) => [key, host.url(commit, file)]),
    ),
  }));
}

const DAY = /^\d{4}-\d{2}-\d{2}$/;

export class DataError extends Error {
  constructor(message) {
    super(message);
    // Without this the console reports a plain "Error", which hides that the
    // file was the problem rather than the code reading it.
    this.name = "DataError";
  }
}

export async function fetchJson(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) {
    throw new DataError(`${path}: ${response.status} ${response.statusText}`);
  }
  return response.json();
}

export async function fetchText(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) {
    throw new DataError(`${path}: ${response.status} ${response.statusText}`);
  }
  return response.text();
}

// One CSV field at a time, because a quoted field may contain a comma and a
// doubled quote stands for one quote.
export function parseCsvLine(line) {
  const fields = [];
  let field = "";
  let quoted = false;
  for (let index = 0; index < line.length; index += 1) {
    const character = line[index];
    if (quoted) {
      if (character === '"') {
        if (line[index + 1] === '"') {
          field += '"';
          index += 1;
        } else {
          quoted = false;
        }
      } else {
        field += character;
      }
    } else if (character === '"') {
      quoted = true;
    } else if (character === ",") {
      fields.push(field);
      field = "";
    } else {
      field += character;
    }
  }
  fields.push(field);
  return fields;
}

function splitRows(text, where) {
  const rows = text
    .split(/\r?\n/)
    .filter((line) => line.trim().length > 0)
    .map(parseCsvLine);
  if (rows.length < 2) {
    throw new DataError(`${where} has a header but no rows.`);
  }
  return rows;
}

function asNumberOrNull(value) {
  if (value === undefined || value === null) return null;
  const text = String(value).trim();
  if (text === "" || text === "-" || text.toLowerCase() === "nan") return null;
  const number = Number(text);
  return Number.isFinite(number) ? number : null;
}

/**
 * A date-keyed table of numeric series, which is what every view consumes.
 *
 * @returns {{dates: string[], series: Record<string, (number|null)[]>}}
 */
export function parseFeatureCsv(text, where = "the feature file") {
  const rows = splitRows(text, where);
  const header = rows[0].map((name) => name.trim());
  if (header[0] !== "date") {
    throw new DataError(`${where}: the first column must be "date", got "${header[0]}".`);
  }
  const names = header.slice(1);
  if (names.length === 0) {
    throw new DataError(`${where} has no series beside the date.`);
  }
  const duplicate = names.find((name, index) => names.indexOf(name) !== index);
  if (duplicate) {
    throw new DataError(`${where}: the column "${duplicate}" appears twice.`);
  }

  const dates = [];
  const series = {};
  for (const name of names) series[name] = [];

  for (let index = 1; index < rows.length; index += 1) {
    const row = rows[index];
    const day = (row[0] || "").trim().slice(0, 10);
    if (!DAY.test(day)) {
      throw new DataError(`${where} line ${index + 1}: "${row[0]}" is not a YYYY-MM-DD date.`);
    }
    dates.push(day);
    names.forEach((name, column) => series[name].push(asNumberOrNull(row[column + 1])));
  }
  return { dates, series };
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
 * row is a part-day that would plot as a collapse at the right edge of every
 * chart.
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
 * @param {{clock?: Date, read?: (path: string) => Promise<unknown>}} options
 */
export async function loadPublished({ clock = new Date(), read = fetchJson, commit = null } = {}) {
  const today = utcDay(clock);

  let payloads = null;
  let source = null;
  const refused = [];
  for (const candidate of sourcesFor(commit)) {
    try {
      payloads = await Promise.all([
        read(candidate.paths.price),
        read(candidate.paths.amounts),
        read(candidate.paths.txSize),
      ]);
      source = candidate;
      break;
    } catch (failure) {
      // One host being down is not a reason to show nothing, but every host
      // being down must be said out loud rather than drawn as an empty chart.
      refused.push(`${candidate.host}: ${failure.message}`);
    }
  }
  if (!payloads) throw new DataError(`could not read the datasets. ${refused.join("; ")}`);
  const [price, amounts, txSize] = payloads;

  const rows = {
    price: completeDays(readPrice(price), today, source.paths.price),
    amounts: completeDays(readAmounts(amounts), today, source.paths.amounts),
    bands: completeDays(readTxSize(txSize).rows, today, source.paths.txSize),
  };
  const labels = readTxSize(txSize).labels;

  const each = {
    price: coverage(rows.price),
    amounts: coverage(rows.amounts),
    bands: coverage(rows.bands),
  };
  const lasts = Object.values(each).map((one) => one.last).filter(Boolean);
  const ahead = Object.values(rows).filter((kept) => kept.ahead)
    .map((kept) => `${kept.where} reaches ${kept.ahead} day(s) past ${today}`);

  return {
    price: rows.price,
    amounts: rows.amounts,
    bands: { labels, rows: rows.bands },
    source: { host: source.host, commit: source.commit },
    coverage: {
      ...each,
      // The day every chart can honestly be drawn through: the earliest of the
      // three last days, not the latest.
      through: lasts.length === 3 ? lasts.reduce((a, b) => (a < b ? a : b)) : null,
      today,
      issues: ahead,
    },
  };
}
