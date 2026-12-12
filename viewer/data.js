// Loading and parsing the files this page draws from, and checking them before
// anything tries to plot them. A bad file should be reported by name here
// rather than produce an empty chart somewhere further on.

export const DATASETS = {
  price: "../datasets/daily_price.json",
  amounts: "../datasets/daily_amounts.json",
  txSize: "../datasets/daily_tx_size.json",
};

// Produced by the feature runners rather than published, so this one is absent
// on a static host until the features are computed here instead.
export const FEATURES_PATH = "../statistics/out/features.csv";
export const SWINGS_PATH = "../statistics/out/swing_detection/swings.csv";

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
export function parseFeatureCsv(text, where = FEATURES_PATH) {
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

/** The swing rows, kept as they are apart from the numbers. */
export function parseSwingsCsv(text, where = SWINGS_PATH) {
  const rows = splitRows(text, where);
  const header = rows[0].map((name) => name.trim());
  const required = ["start_date", "end_date", "direction"];
  for (const name of required) {
    if (!header.includes(name)) {
      throw new DataError(`${where} has no "${name}" column.`);
    }
  }
  return rows.slice(1).map((row) => {
    const swing = {};
    header.forEach((name, column) => {
      const raw = row[column];
      const number = asNumberOrNull(raw);
      swing[name] = number === null ? (raw === undefined ? null : String(raw).trim()) : number;
    });
    return swing;
  });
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

/** Everything the published views need, fetched together. */
export async function loadPublished() {
  const [price, amounts, txSize] = await Promise.all([
    fetchJson(DATASETS.price),
    fetchJson(DATASETS.amounts),
    fetchJson(DATASETS.txSize),
  ]);
  return {
    price: readPrice(price),
    amounts: readAmounts(amounts),
    txSize: readTxSize(txSize),
  };
}
