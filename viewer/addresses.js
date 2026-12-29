// How the bitcoin is spread over addresses, and the two ways of drawing it.
//
// A number of addresses and an amount of bitcoin are two measures, so they are
// never on one axis: the chart draws one, and a reader picks which.

import { grouped, precise } from "./plots.js";

// Whole bitcoin from a hundred up: "44,761.049" beside "7,236,833.5" reads as
// forty-four million. Below that the decimals are most of what there is to say.
const held = (value) => `${value >= 100 ? grouped.format(Math.round(value)) : precise(value)} BTC`;

/** What the lines are, by the name a link gives it. */
export const MEASURES = {
  number: {
    counts: (row) => row.addresses,
    text: (value) => grouped.format(value),
    lines: "how many addresses hold bitcoin",
  },
  bitcoin: {
    counts: (row) => row.bitcoin,
    text: held,
    lines: "how much bitcoin the addresses of each band hold together, in BTC,",
  },
};

/** What the highest band holds of all there is, with the day spelled by `longDay`. */
export function describeAddresses(rows, labels, longDay) {
  const last = rows.at(-1);
  if (!last) return "";
  const when = `At the end of ${longDay(last.date)}`;
  const [count, amount] = [last.addresses.at(-1), last.bitcoin.at(-1)];
  const all = last.bitcoin.reduce((sum, value) => sum + value, 0);
  const band = labels.at(-1);
  if (count === 0) return `${when}, no address held ${band}.`;
  const who = count === 1 ? "one address" : `${grouped.format(count)} addresses`;
  return `${when}, ${who} with ${band} held ${Math.round((100 * amount) / all)}% of all bitcoin.`;
}
