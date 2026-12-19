// What a number on this site is in.
//
// A chart that prints 91.5k and leaves the reader to guess is not a chart of
// anything. Every series names a unit from this table, beside the computation
// that produced it, so the unit is read off the formula and not off the name:
// `atr` and `atr_pct` differ by a division and are not in the same thing.
//
// Two spellings, because two places ask differently. `phrase` goes under a
// heading, where there is room for a sentence and the reader has not yet seen
// a number. `short` goes beside the number itself, in a tooltip, where it has
// to be a word or it crowds out the figure it is labelling.
//
// A dimensionless series has no `short`. A ratio of two prices is in nothing,
// and " ratio" after it would be a unit invented to fill the space; the phrase
// under the heading is where it gets explained.

/** @typedef {{short: string, phrase: string}} Unit */

/** @type {Record<string, Unit>} */
export const UNITS = {
  // The price dataset is Binance's BTCUSDT, so the quote is the token and not
  // the currency. USDT has traded off its peg, which is small against a chart
  // spanning two orders of magnitude and is still not a dollar.
  usdt: { short: "USDT", phrase: "USDT per BTC" },
  btc: { short: "BTC", phrase: "BTC" },
  transactions: { short: "tx", phrase: "transactions" },
  days: { short: "days", phrase: "days" },
  sd: { short: "\u03c3", phrase: "standard deviations" },

  log_return: { short: "", phrase: "log returns" },
  log_return_change: {
    short: "",
    phrase: "the day-on-day change in a daily log return",
  },
  volatility: {
    short: "",
    phrase: "daily volatility, a standard deviation of log returns",
  },
  share: { short: "", phrase: "a share from 0 to 1" },
  signed_share: { short: "", phrase: "a share from \u22121 to 1" },
  ratio: { short: "", phrase: "a multiple, 1 being the average" },
  fraction_of_price: { short: "", phrase: "a fraction of the price" },
  log_btc: { short: "", phrase: "the natural log of an amount in BTC" },
  change: { short: "", phrase: "day-on-day change, 0.05 being +5%" },
};

/**
 * The unit a series is in, or null for one nothing has declared.
 *
 * Null rather than a guess or a throw: a series can reach a chart before this
 * table has caught up with it, and a chart that refuses to draw is worse than
 * one that says less. What it costs is a subtitle that cannot name everything,
 * which `unitPhrases` says out loud.
 */
export function unitOf(name, units) {
  const key = units?.[name];
  return key && key in UNITS ? UNITS[key] : null;
}

/** What goes beside the number, which is nothing at all for most of them. */
export function unitSuffix(name, units) {
  return unitOf(name, units)?.short ?? "";
}

/**
 * The distinct units these series are in, in the order they are first drawn,
 * for the sentence under a heading.
 *
 * Distinct, because thirty moving averages are one answer to "in what?" and
 * thirty of them is not a sentence. The order follows the series rather than
 * this table, so the first thing named is the first thing drawn.
 */
export function unitPhrases(names, units) {
  const seen = new Set();
  const phrases = [];
  let unknown = false;
  for (const name of names) {
    const unit = unitOf(name, units);
    if (unit === null) {
      unknown = true;
      continue;
    }
    if (seen.has(unit.phrase)) continue;
    seen.add(unit.phrase);
    phrases.push(unit.phrase);
  }
  return { phrases, unknown };
}

/**
 * Those phrases as the clause that goes in a subtitle, empty when there is
 * nothing to say.
 *
 * A series whose unit is not declared makes the clause say so, because the
 * alternative is a sentence that names two units for a chart drawing three
 * series and reads as though it named them all.
 */
export function unitsClause(names, units) {
  const { phrases, unknown } = unitPhrases(names, units);
  const named = phrases.length === 0
    ? ""
    : (phrases.length === 1
      ? phrases[0]
      : `${phrases.slice(0, -1).join(", ")} and ${phrases[phrases.length - 1]}`);
  if (!unknown) return named;
  return named === "" ? "units not recorded" : `${named}, and some not recorded`;
}
