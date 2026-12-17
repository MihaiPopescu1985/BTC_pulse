// The figures an article cites out of its own results.
//
// An article that answers its question offline writes a `results.json` beside
// its text, and the two are committed together and never change again. So the
// prose does not type a figure: it writes the key the analysis gave it --
// `#numbers.excess_kurtosis` -- and the page looks it up when the page is read.
//
// Nothing here guards against drift; the results are frozen, so there is none.
// What it guards against is a figure that was never computed. A key that is not
// in the results cannot be quietly plausible in the way a typed number can: it
// shows as a failure in the text and fails a test against the article's own
// results file.
//
// The format is the article's business, not the analysis's. The analysis writes
// the value it measured, with all the digits it measured it to, and the
// sentence says how many of them it wants to show.

const CITATION = /`(#[^`]*)`/g;
// A fenced block is a sample of something, not part of the sentence. An
// article that explains how a citation is written has to be able to show one
// without the page resolving it -- and the page that does the explaining is in
// this repository, so this is not hypothetical.
const FENCE = /^(```|~~~)[\s\S]*?^\1[^\n]*$/gm;
// A name, then any number of steps: another name, or a position in a list.
// The first step is never a position -- the sections of a results file are
// named -- so `2bad` is still refused.
const KEY = /^[A-Za-z_]\w*(\.(?:[A-Za-z_]\w*|\d+))*$/;
const DIGITS = /^[0-6]$/;

/** How a value may be written. A bare digit count is a format of its own. */
export const FORMATS = ["percent", "count", "date", "sci"];

export class ResultError extends Error {
  constructor(message) {
    super(message);
    this.name = "ResultError";
  }
}

const grouped = (digits) => new Intl.NumberFormat("en-GB", {
  minimumFractionDigits: digits, maximumFractionDigits: digits,
});

const SUPERSCRIPT = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³",
  4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };

/**
 * One citation's key and format, checked.
 *
 * @param {string} text  the backticked span, `#key` or `#key format digits`
 */
export function readCitation(text, where = "a citation") {
  const body = String(text).replace(/^#/, "").trim();
  if (body.length === 0) throw new ResultError(`${where}: "#" names no result.`);
  const [key, ...rest] = body.split(/\s+/);
  if (!KEY.test(key)) {
    throw new ResultError(`${where}: "${key}" is not the name of a result.`);
  }
  if (rest.length > 2) {
    throw new ResultError(`${where}: "${body}" says more than a result, a format and a `
      + "number of decimals.");
  }
  let format = null;
  let digits = null;
  for (const part of rest) {
    if (DIGITS.test(part)) {
      if (digits !== null) throw new ResultError(`${where}: "${body}" asks for decimals twice.`);
      digits = Number(part);
      continue;
    }
    if (!FORMATS.includes(part)) {
      throw new ResultError(`${where}: "${part}" is not a format. There are `
        + `${FORMATS.join(", ")}, and a number of decimals from 0 to 6.`);
    }
    if (format !== null) throw new ResultError(`${where}: "${body}" asks for two formats.`);
    format = part;
  }
  if (format === "date" && digits !== null) {
    throw new ResultError(`${where}: a date has no decimals.`);
  }
  if (format === "count" && digits !== null) {
    throw new ResultError(`${where}: a count is whole and has no decimals.`);
  }
  return { key, format, digits };
}

/**
 * The prose, and the fenced blocks in it, in the order they appear.
 *
 * Everything here works on the prose alone: a citation inside a fence is being
 * shown, not made.
 */
function pieces(markdown) {
  const text = String(markdown);
  const parts = [];
  let last = 0;
  for (const found of text.matchAll(FENCE)) {
    parts.push({ prose: text.slice(last, found.index) }, { fence: found[0] });
    last = found.index + found[0].length;
  }
  parts.push({ prose: text.slice(last) });
  return parts;
}

/** Every `#key` citation written in the prose, in the order it appears. */
export function findCitations(markdown) {
  const found = [];
  const prose = pieces(markdown).map((part) => part.prose ?? "").join("\n");
  for (const [whole, text] of String(prose).matchAll(CITATION)) {
    const where = `citation ${JSON.stringify(text)}`;
    try {
      found.push({ whole, text, ...readCitation(text, where) });
    } catch (thrown) {
      found.push({ whole, text, error: thrown.message });
    }
  }
  return found;
}

/**
 * One article's results, checked for the shape every analysis writes.
 *
 * The three sections are the whole contract between an analysis and its page:
 * what it was run against, the figures the prose cites, and the series its
 * charts are drawn from.
 */
export function readResults(payload, where = "results.json") {
  const object = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
  if (!object(payload)) throw new ResultError(`${where} is not a set of keys and values.`);
  for (const section of ["meta", "numbers", "charts"]) {
    if (!object(payload[section])) {
      throw new ResultError(`${where} has no "${section}" section.`);
    }
  }
  for (const field of ["dataset_commit", "first_day", "last_day", "n"]) {
    if (payload.meta[field] === undefined) {
      throw new ResultError(`${where}: meta says no "${field}".`);
    }
  }
  return payload;
}

/**
 * The value one key names, or a failure saying which step of the path is
 * missing.
 *
 * Only what the analysis actually wrote is reachable: an own key of an object,
 * or a position inside a list. Anything a plain object happens to carry --
 * `length` on a list, `toString` on either -- is not a figure anybody measured,
 * and resolving it would put JavaScript's own furniture in an article.
 */
export function valueAt(key, results) {
  let here = results;
  const walked = [];
  for (const step of key.split(".")) {
    const reachable = Array.isArray(here)
      ? /^\d+$/.test(step) && Number(step) < here.length
      : here !== null && typeof here === "object" && Object.hasOwn(here, step);
    if (!reachable) {
      const so_far = walked.length > 0 ? ` (${walked.join(".")} has no "${step}")` : "";
      throw new ResultError(`the results hold no "${key}"${so_far}.`);
    }
    here = here[step];
    walked.push(step);
  }
  if (here !== null && typeof here === "object") {
    throw new ResultError(`"${key}" is a section of the results, not a figure.`);
  }
  return here;
}

const DAY = /^\d{4}-\d{2}-\d{2}$/;

/** One value written the way the sentence asked for it. */
export function format(value, { format: how = null, digits = null } = {}, key = "a result") {
  if (how === "date") {
    if (typeof value !== "string" || !DAY.test(value)) {
      throw new ResultError(`"${key}" is ${JSON.stringify(value)}, which is not a day.`);
    }
    return new Date(`${value}T00:00:00Z`).toLocaleDateString("en-GB",
      { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  }
  if (how === null && digits === null) {
    // No format asked for: the value as the analysis wrote it. A string comes
    // through untouched, which is what a day or a label wants.
    return String(value);
  }
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new ResultError(`"${key}" is ${JSON.stringify(value)}, which cannot be `
      + "written as a number.");
  }
  if (how === "count") {
    if (!Number.isInteger(value)) {
      throw new ResultError(`"${key}" is ${value}, which is not a whole count.`);
    }
    return grouped(0).format(value);
  }
  if (how === "sci") {
    // For the p-values a long tail produces, where every digit before the
    // exponent is noise and the exponent is the whole point.
    const [mantissa, exponent] = value.toExponential(digits ?? 1).split("e");
    const power = [...exponent.replace("+", "")].map((sign) => SUPERSCRIPT[sign]).join("");
    return `${mantissa} × 10${power}`;
  }
  if (how === "percent") {
    return `${grouped(digits ?? 0).format(value * 100)}%`;
  }
  return grouped(digits).format(value);
}

/**
 * Every citation resolved, with what each one failed on.
 *
 * @returns {{citations: Array, failures: string[]}}
 */
export function checkCitations(markdown, results) {
  const citations = findCitations(markdown).map((citation) => {
    if (citation.error) return citation;
    try {
      const value = valueAt(citation.key, results);
      return { ...citation, value, shown: format(value, citation, citation.key) };
    } catch (thrown) {
      return { ...citation, error: thrown.message };
    }
  });
  return {
    citations,
    failures: citations.filter((one) => one.error)
      .map((one) => `\`${one.text}\`: ${one.error}`),
  };
}

/** The prose with every citation replaced by the figure it names. */
export function render(markdown, results) {
  return pieces(markdown)
    .map((part) => (part.fence !== undefined ? part.fence : one(part.prose, results)))
    .join("");
}

function one(prose, results) {
  return String(prose).replace(CITATION, (whole, text) => {
    let citation;
    try {
      citation = readCitation(text, `citation ${JSON.stringify(text)}`);
      return format(valueAt(citation.key, results), citation, citation.key);
    } catch (thrown) {
      // Visible in the sentence rather than silently missing from it.
      return `[${thrown.message}]`;
    }
  });
}
