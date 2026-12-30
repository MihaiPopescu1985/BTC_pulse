// Where a link to a chart the dashboard no longer draws goes: the explorer,
// which draws the same series.
//
// Published articles and copied links name these charts, and neither can be
// changed. So the dashboard goes on reading them, and hands them over with
// their period, their scale and the commit they are pinned to.

import { DEFAULTS, EXPLORER, EXPLORER_DEFAULTS, writeSearch } from "./url-state.js";

/** The bands of a transaction's value, and of what an address holds. */
const BANDS = [
  "0-0.001 BTC", "0.001-0.01 BTC", "0.01-0.1 BTC", "0.1-1 BTC",
  "1-10 BTC", "10-100 BTC", "100-1000 BTC", "1000+ BTC",
];

/** The explorer's series behind each chart, by the name a link gives them. */
const SERIES = {
  price: () => ["candles"],
  amounts: () => ["daily_amount"],
  bands: () => BANDS,
  addresses: ({ addresses }) => BANDS.map((band) => (addresses === "bitcoin"
    ? `bitcoin in addresses with ${band}`
    : `addresses with ${band}`)),
  fees: () => ["median_fee_rate"],
  coins: () => ["coins_created", "coins_spent"],
};

/** The charts of this link that the dashboard does not draw. */
export function movedCharts(state) {
  const moved = state.charts.filter((id) => id !== "price");
  // A link that says how to draw the addresses, and names no chart, was made
  // when they were among the charts shown to everybody.
  return moved.length === 0 && state.addresses !== DEFAULTS.addresses ? ["addresses"] : moved;
}

/**
 * The explorer's address for a dashboard link, or null for one the dashboard
 * answers itself. That is a link to the price, and one that asks which earlier
 * weeks looked like a week it names, which only the dashboard can say.
 *
 * Two charts share one picture, each on its own side. More than two would not
 * have a side each, so every series then gets a chart of its own.
 */
export function explorerLink(state) {
  const moved = movedCharts(state);
  if (moved.length === 0 || state.q !== null || state.qlen !== DEFAULTS.qlen) return null;
  const charts = state.charts.filter((id) => moved.includes(id) || id === "price");
  // Named by nobody, the price does not come along with the addresses.
  const drawn = moved.every((id) => state.charts.includes(id)) ? charts : moved;
  return `explore.html${writeSearch({
    ...EXPLORER_DEFAULTS,
    from: state.from, to: state.to, scale: state.scale, data: state.data,
    series: drawn.flatMap((id) => SERIES[id](state)),
    layout: drawn.length > 2 ? "stacked" : "overlay",
  }, { shape: EXPLORER })}`;
}
