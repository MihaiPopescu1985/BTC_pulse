// One table of every series the explorer can draw, on one date axis.
//
// The explorer used to hold five tables, one per tab, and a tab boundary is a
// boundary a chart cannot cross: a price feature and an on-chain amount could
// not be drawn against each other, because they were never in the same
// payload. Overlaying is what the page is for, so there is one table, and what
// the tabs were becomes a selection over it.
//
// Nothing here fetches. The tables are built from what the loader already
// returns, so the explorer inherits the host fallback, the pinned commit and
// the part-day treatment rather than arranging its own.

import { computeOnchainFeatures, UNITS as ONCHAIN_UNITS } from "./onchain.js";
import { computeFeatures, UNITS as PRICE_UNITS } from "./price.js";

/**
 * Several named tables on one date axis.
 *
 * Each is `{name, dates, series}` with `dates` in order, which is the shape
 * every computation here returns. Merging is on the union of the days and
 * never on the assumption that the files agree about which days exist: they
 * are built from the same chain and usually do, but a day present in one and
 * absent from another is a gap in that series rather than a shift in the rest.
 *
 * A name held by two tables is refused. Keeping one of the two silently would
 * make a chart that cannot be read back to what drew it.
 *
 * A table's `units` travel with its series: the unit is declared beside the
 * computation, and merging is the only place the two could come apart.
 *
 * @param {Array<{name: string, dates: string[], series: Record<string, (number|null)[]>,
 *                units?: Record<string, string>}>} tables
 * @returns {{dates: string[], series: Record<string, (number|null)[]>,
 *            units: Record<string, string>,
 *            groups: Array<{name: string, series: string[]}>}}
 */
export function mergeTables(tables) {
  const days = new Set();
  for (const table of tables) for (const day of table.dates) days.add(day);
  const dates = [...days].sort();
  const position = new Map(dates.map((day, index) => [day, index]));

  const series = {};
  const units = {};
  const groups = [];
  for (const table of tables) {
    const at = table.dates.map((day) => position.get(day));
    const held = [];
    for (const [name, values] of Object.entries(table.series)) {
      if (name in series) throw new Error(`two tables both hold "${name}"`);
      const placed = new Array(dates.length).fill(null);
      for (let index = 0; index < at.length; index += 1) {
        placed[at[index]] = values[index] ?? null;
      }
      series[name] = placed;
      if (table.units?.[name]) units[name] = table.units[name];
      held.push(name);
    }
    groups.push({ name: table.name, series: held });
  }
  return { dates, series, units, groups };
}

/** A list of rows into the table shape, under one name. */
const columnOf = (rows, pick) => rows.map(pick);

/**
 * The four tables the explorer draws from, named for what a reader would call
 * them. Kept apart until they are merged so the picker has something to group
 * by: which file a series came out of is the only grouping that is true before
 * anybody measures how they relate.
 *
 * @param {{price: Array, amounts: Array, bands: {labels: string[], rows: Array}}} published
 */
export function tablesFrom(published) {
  const chainDates = published.amounts.map((row) => row.date);
  const bandDates = published.bands.rows.map((row) => row.date);

  const bands = {};
  published.bands.labels.forEach((label, index) => {
    bands[label] = columnOf(published.bands.rows, (row) => row.counts[index]);
  });

  return [
    { name: "price", ...computeFeatures(published.price), units: PRICE_UNITS },
    {
      name: "amounts",
      dates: chainDates,
      series: { daily_amount: columnOf(published.amounts, (row) => row.amount) },
      // The published total of transaction outputs, in bitcoin.
      units: { daily_amount: "btc" },
    },
    {
      name: "bands",
      dates: bandDates,
      series: bands,
      // The bands are named for value and counted in transactions: the label
      // says BTC and the number does not.
      units: Object.fromEntries(published.bands.labels.map((label) => [label, "transactions"])),
    },
    {
      name: "on-chain",
      ...computeOnchainFeatures(published.amounts, published.bands),
      units: ONCHAIN_UNITS,
    },
  ];
}

/** Everything, on one axis. */
export function tableFrom(published) {
  return mergeTables(tablesFrom(published));
}

/**
 * The named selections, which are what the five tabs were.
 *
 * A tab was a fixed set of series and a layout, and nothing else about it was
 * its own, so they are data rather than modules now. A reader who wants the
 * price view picks it and then adds whatever else they came for, which is what
 * the tabs did not allow.
 *
 * `series` names them outright; `group` takes a whole table, for the one
 * selection whose members are named by the dataset rather than by this file.
 */
export const SELECTIONS = [
  {
    id: "price",
    label: "Price",
    about: "The daily close under its moving averages, in USDT.",
    series: ["close", "sma_5", "sma_10", "sma_20", "sma_30"],
  },
  {
    id: "candles",
    label: "Candles",
    about: "Open, high, low and close, which the swing overlay sits on.",
    series: ["open", "high", "low", "close"],
  },
  {
    id: "amounts",
    label: "Amounts",
    about: "Total bitcoin in transaction outputs per UTC day.",
    series: ["daily_amount"],
  },
  {
    id: "bands",
    label: "Value bands",
    about: "Main-chain transactions counted in each of eight value bands.",
    group: "bands",
  },
  {
    id: "onchain",
    label: "On-chain shape",
    about: "What the published counts say about how a day was distributed.",
    group: "on-chain",
  },
];

/**
 * The series a selection draws from this table, in its own order.
 *
 * A name the table does not hold is left out rather than drawn as an empty
 * line, so a selection survives a feature being renamed and says less instead
 * of saying nothing.
 */
export function selectionFor(selection, table) {
  if (selection.group) {
    return (table.groups.find((one) => one.name === selection.group) ?? { series: [] }).series;
  }
  return selection.series.filter((name) => name in table.series);
}
