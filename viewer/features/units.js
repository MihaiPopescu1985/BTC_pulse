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

/**
 * `axis` is what the number is in, when that is broader than the entry itself.
 * Three volatilities are three estimators of one quantity: they differ in what
 * they read, so they need different phrases, and they are all a daily move on
 * one scale, so they belong on one axis. Without this a chart would answer a
 * difference in wording by growing a second y-axis, which is the opposite of
 * what the wording was for. Entries that leave it out are their own axis.
 *
 * `none` marks a unit in which zero says that there was nothing that day: no
 * transaction, no coin, no fee. A log axis has no zero, and may leave such a
 * day out. Everywhere else zero is a measurement -- a run of no days, a candle
 * with no shadow -- and leaving it out would hide what was measured.
 *
 * `ends` are the lowest and the highest a number in this unit is drawn
 * between, for one whose place between them is what it says. A chart fitted to
 * its data would draw a year between 40 and 60 as high as one from 0 to 100.
 *
 * @typedef {{short: string, phrase: string, axis?: string, none?: boolean,
 *            ends?: [number, number]}} Unit
 */

/** @type {Record<string, Unit>} */
export const UNITS = {
  // The price dataset is Binance's BTCUSDT, so the quote is the token and not
  // the currency. USDT has traded off its peg, which is small against a chart
  // spanning two orders of magnitude and is still not a dollar.
  usdt: { short: "USDT", phrase: "USDT per BTC" },
  btc: { short: "BTC", phrase: "BTC", none: true },
  transactions: { short: "tx", phrase: "transactions", none: true },
  coins: { short: "coins", phrase: "coins", none: true },
  addresses: { short: "addresses", phrase: "addresses at the end of the day", none: true },
  fee_rate: { short: "sat/vB", phrase: "satoshi per virtual byte", none: true },
  days: { short: "days", phrase: "days" },
  percent: { short: "%", phrase: "percent" },
  // A change between two percentages: from 34% to 36% is two points.
  points: { short: "points", phrase: "percentage points" },
  year_share: {
    short: "%",
    phrase: "the percent of the 365 days before it on which the value was lower",
    ends: [0, 100],
  },
  sd: { short: "\u03c3", phrase: "standard deviations" },

  log_return: { short: "", phrase: "log returns" },
  log_return_change: {
    short: "",
    phrase: "the day-on-day change in a daily log return",
  },
  // Six series carry a volatility, and all six estimate one thing: how big a
  // day's move is at the moment. They differ in what they read, which each
  // feature's own name says -- Parkinson and Garman-Klass are the established
  // names for reading the day's range, EWMA for weighting recent days more,
  // semi for counting one direction only.
  //
  // What the name cannot say is the scale, so the unit says it: these are per
  // day. That is worth a `short` even though a log return is dimensionless,
  // because "/day" is not a unit invented to fill the space -- an article on
  // this site quotes an annualised volatility, larger by the root of 365, and
  // a reader meeting 0.035 on a chart and 0.67 in an article has no way to
  // see that they agree unless both say which they are.
  //
  // Three keys rather than one. A single phrase used to call all six "a
  // standard deviation of log returns", which only one of them is: Parkinson
  // and Garman-Klass never look at a return, and the semi-volatilities leave
  // half the days out. Three estimators that differ in what they measure are
  // three answers to "in what?", which is the deduplication above working
  // rather than failing.
  // No comma inside these three. `unitsClause` joins phrases with commas, and
  // a chart may well draw one of each, so a comma within a phrase reads as the
  // boundary between two.
  volatility: {
    axis: "volatility",
    short: "/day",
    phrase: "daily volatility measured close to close",
  },
  range_volatility: {
    axis: "volatility",
    short: "/day",
    phrase: "daily volatility measured from the day's high-low range",
  },
  semi_volatility: {
    axis: "volatility",
    short: "/day",
    phrase: "daily volatility of moves in one direction only",
  },
  share: { short: "", phrase: "a share from 0 to 1", ends: [0, 1] },
  // A share too, and one that stays so close to nought that an axis up to 1
  // would draw it as a flat line. So it has no ends and an axis of its own.
  small_share: { short: "", phrase: "a share of all transactions" },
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

/**
 * The axis a series belongs on: its own unit, unless that unit names a broader
 * one. Undeclared series share one axis, which `axesFor` relies on.
 */
export function axisOf(name, units) {
  const key = units?.[name];
  if (!key || !(key in UNITS)) return "";
  return UNITS[key].axis ?? key;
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
