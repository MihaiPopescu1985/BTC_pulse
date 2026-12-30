// The indicators from the chain: one for each question about how it is used.
//
// Amounts and counts are added up over a week. Weekends differ from weekdays
// on the chain, and by how much has changed over the years, so a day against
// the day before it says mostly which day of the week it is. A week always
// holds the same seven.
//
// Descriptive only. Nothing here is a signal.

import { finiteOnly, map2, rollingSum, shift } from "./series.js";

const WEEK = 7;
const MONTH = 30;
const MS_PER_DAY = 86400000;

/** What each of these is in. */
export const UNITS = {
  amount_7: "btc",
  transactions_7: "transactions",
  large_share_7: "percent",
  splitting_7: "percent",
  large_held_change_30: "points",
  addresses_change_30: "percent",
};

/**
 * The values, with a gap wherever the rows behind a day do not go back the
 * number of days they are counted as.
 *
 * The first days of the chain are not all there: a block was found on the 3rd
 * of January 2009 and the next on the 9th. Seven rows there are not a week.
 */
function acrossDays(dates, values, days) {
  return values.map((value, index) => {
    const first = dates[index - days + 1];
    if (first === undefined) return null;
    const apart = (Date.parse(dates[index]) - Date.parse(first)) / MS_PER_DAY;
    return apart === days - 1 ? value : null;
  });
}

const total = (values) => values.reduce((sum, value) => sum + value, 0);

/** Added up over the week that ends on each day. */
const weekly = (dates, values) => acrossDays(dates, rollingSum(values, WEEK), WEEK);

/** Against thirty days before, by a comparison of the two. */
const sinceMonth = (dates, values, compare) =>
  acrossDays(dates, map2(values, shift(values, MONTH), compare), MONTH + 1);

/**
 * One table for each published file, on the days of that file.
 *
 * Coins and addresses are left out where a pinned commit is older than their
 * files.
 *
 * @param {{amounts: Array, bands: {rows: Array}, coins?: Array|null, addresses?: Array|null}} published
 * @returns {Array<{dates: string[], series: Record<string, (number|null)[]>}>}
 */
export function chainIndicators({ amounts, bands, coins, addresses }) {
  const tables = [];
  const add = (rows, compute) => {
    const dates = rows.map((row) => row.date);
    const series = Object.fromEntries(Object.entries(compute(dates))
      .map(([name, values]) => [name, finiteOnly(values)]));
    tables.push({ dates, series });
  };

  add(amounts, (dates) => ({ amount_7: weekly(dates, amounts.map((row) => row.amount)) }));

  add(bands.rows, (dates) => {
    const all = weekly(dates, bands.rows.map((row) => total(row.counts)));
    const large = weekly(dates, bands.rows.map((row) => row.counts.at(-1)));
    return {
      transactions_7: all,
      large_share_7: map2(large, all, (some, every) => (100 * some) / every),
    };
  });

  if (coins) {
    add(coins, (dates) => {
      const created = weekly(dates, coins.map((row) => row.created));
      const spent = weekly(dates, coins.map((row) => row.spent));
      // Above zero more coins were made than used up, which is splitting.
      return { splitting_7: map2(created, spent, (made, used) => (100 * (made - used)) / (made + used)) };
    });
  }

  if (addresses) {
    add(addresses, (dates) => {
      const share = addresses.map((row) => (100 * row.bitcoin.at(-1)) / total(row.bitcoin));
      const holding = addresses.map((row) => total(row.addresses));
      return {
        large_held_change_30: sinceMonth(dates, share, (now, before) => now - before),
        addresses_change_30: sinceMonth(dates, holding, (now, before) => 100 * (now / before - 1)),
      };
    });
  }
  return tables;
}
