// Numbers an article cites, and the claims its prose makes about them.
//
// An article never types a figure. It writes a call -- `=share(0-0.001 BTC,
// 2026-12-12)` -- and the page computes it when it is read, so the text cannot
// drift from the data. That alone is not enough: a computed number is always
// current, but the sentence around it was written against a particular value
// and stops being true when the value moves. "Nearly six in ten" survives 58%
// and does not survive 30%.
//
// So an article also states what it is relying on, in a `claims` block, and a
// test checks those against the published datasets. A failing claim does not
// mean the number is wrong; it means the prose that leans on it needs reading
// again.

const CITATION = /`(=[^`]+)`/g;
const CALL = /^=?\s*([A-Za-z_]\w*)\s*\((.*)\)\s*$/;
const CLAIMS_BLOCK = /```claims\n([\s\S]*?)```/g;
const COMPARISON = /^(.*?)\s*(>=|<=|==|>|<)\s*(.*)$/;

export class ArticleError extends Error {
  constructor(message) {
    super(message);
    this.name = "ArticleError";
  }
}

/** Every `=call(...)` written in the prose, in the order it appears. */
export function findCitations(markdown) {
  const found = [];
  for (const [, call] of markdown.matchAll(CITATION)) {
    const parsed = CALL.exec(call.trim());
    // A backticked span starting with "=" that is not a call is a mistake
    // worth seeing, not a code sample to skip: nothing else in an article
    // begins that way.
    if (!parsed) {
      found.push({ call, error: `"${call}" is not a call` });
      continue;
    }
    found.push({ call, name: parsed[1], args: splitArguments(parsed[2]) });
  }
  return found;
}

function splitArguments(text) {
  return text.split(",").map((part) => part.trim()).filter((part) => part.length > 0);
}

/**
 * The lines of every ```claims block. A claim compares two sides, each either
 * a call or a plain number.
 */
export function findClaims(markdown) {
  const claims = [];
  for (const [, body] of markdown.matchAll(CLAIMS_BLOCK)) {
    for (const raw of body.split("\n")) {
      const line = raw.trim();
      if (line.length === 0 || line.startsWith("#")) continue;
      const parts = COMPARISON.exec(line);
      if (!parts) {
        claims.push({ line, error: "not a comparison" });
        continue;
      }
      claims.push({ line, left: parts[1].trim(), operator: parts[2], right: parts[3].trim() });
    }
  }
  return claims;
}

/**
 * The functions an article may call, bound to one set of datasets.
 *
 * @param {{price: Array, txSize: {labels: string[], rows: Array}}} datasets
 */
export function facts({ price, txSize }) {
  const byDate = new Map(price.map((row) => [row.date, row]));
  const bands = new Map(txSize.rows.map((row) => [row.date, row]));
  // The symbol is written rather than asked for: Intl's "currency" style spells
  // USD as "US$" under en-GB, and an article's figures should not depend on
  // which locale the reader's browser reports.
  const grouped = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
  const money = { format: (value) => `$${grouped.format(value)}` };
  const whole = grouped;

  const bandTotal = (row) => row.counts.reduce((sum, count) => sum + count, 0);

  return {
    close(date) {
      const row = byDate.get(date);
      if (!row) throw new ArticleError(`no price for ${date}`);
      return { value: row.close, text: money.format(row.close) };
    },
    share(label, date) {
      const row = bands.get(date);
      if (!row) throw new ArticleError(`no bands for ${date}`);
      const index = txSize.labels.indexOf(label);
      if (index < 0) throw new ArticleError(`no band "${label}"`);
      const total = bandTotal(row);
      if (total === 0) throw new ArticleError(`no transactions on ${date}`);
      const value = (row.counts[index] / total) * 100;
      return { value, text: `${value.toFixed(1)}%` };
    },
    transactions(date) {
      const row = bands.get(date);
      if (!row) throw new ArticleError(`no bands for ${date}`);
      const value = bandTotal(row);
      return { value, text: whole.format(value) };
    },
    day(date) {
      const parsed = new Date(`${date}T00:00:00Z`);
      if (Number.isNaN(parsed.getTime())) throw new ArticleError(`${date} is not a day`);
      return {
        value: parsed.getTime(),
        text: parsed.toLocaleDateString("en-GB", {
          day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
        }),
      };
    },
  };
}

/** One call, against one set of facts. Throws rather than guessing. */
export function evaluate(name, args, table) {
  const fact = table[name];
  if (typeof fact !== "function") throw new ArticleError(`no function "${name}"`);
  return fact(...args);
}

function side(text, table) {
  if (/^-?\d+(\.\d+)?$/.test(text)) return { value: Number(text), text };
  const parsed = CALL.exec(text);
  if (!parsed) throw new ArticleError(`"${text}" is neither a number nor a call`);
  return evaluate(parsed[1], splitArguments(parsed[2]), table);
}

const COMPARE = {
  ">": (a, b) => a > b,
  "<": (a, b) => a < b,
  ">=": (a, b) => a >= b,
  "<=": (a, b) => a <= b,
  "==": (a, b) => a === b,
};

/**
 * Resolve every citation and test every claim in one article.
 *
 * @returns {{citations: Array, claims: Array, failures: string[]}}
 */
export function checkArticle(markdown, table) {
  const citations = findCitations(markdown).map((citation) => {
    if (citation.error) return citation;
    try {
      return { ...citation, ...evaluate(citation.name, citation.args, table) };
    } catch (failure) {
      return { ...citation, error: failure.message };
    }
  });

  const claims = findClaims(markdown).map((claim) => {
    if (claim.error) return claim;
    try {
      const left = side(claim.left, table);
      const right = side(claim.right, table);
      const held = COMPARE[claim.operator](left.value, right.value);
      // The measured values travel with the result either way: a claim that
      // failed is only useful if it says what the data actually says.
      return { ...claim, held, measured: `${left.text} ${claim.operator} ${right.text}` };
    } catch (failure) {
      return { ...claim, error: failure.message };
    }
  });

  const failures = [
    ...citations.filter((one) => one.error).map((one) => `${one.call}: ${one.error}`),
    ...claims.filter((one) => one.error).map((one) => `${one.line}: ${one.error}`),
    ...claims.filter((one) => one.held === false).map((one) => `${one.line} — but ${one.measured}`),
  ];
  return { citations, claims, failures };
}

/** The prose with every citation replaced by what it computes. */
export function render(markdown, table) {
  return markdown.replace(CITATION, (whole, call) => {
    const parsed = CALL.exec(call.trim());
    if (!parsed) return `[${call} is not a call]`;
    try {
      return evaluate(parsed[1], splitArguments(parsed[2]), table).text;
    } catch (failure) {
      // Visible in the text rather than silently plausible.
      return `[${failure.message}]`;
    }
  });
}
