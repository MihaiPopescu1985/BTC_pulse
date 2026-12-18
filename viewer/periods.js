// The period presets, and the arithmetic that turns one into a pair of days.
//
// Presets count back from the last complete day rather than from today: the
// datasets end when they end, and a reader asking for "1 year" means the year
// the data has, not the year the calendar has.

const MS_PER_DAY = 86400000;

/** Preset name to length in days. `All` is every day there is, so it has none. */
export const PRESETS = Object.freeze({
  "1M": 30,
  "3M": 90,
  "1Y": 365,
  "4Y": 1460,
  All: null,
});

export const PRESET_NAMES = Object.freeze(Object.keys(PRESETS));

// What a link that names no period means. Not `All`: the dashboard is read to
// see what the chain is doing lately, and nine years of daily data answers a
// different question from the one most readers arrive with. The whole history
// is one button away, and a link to it spells its days out.
export const DEFAULT_PERIOD = "1M";

const at = (day) => new Date(`${day}T00:00:00Z`).getTime();
const asDay = (ms) => new Date(ms).toISOString().slice(0, 10);

/**
 * The range a preset means, given the data's own last and first days.
 *
 * Every preset, `All` included, comes back as two real days. A link that
 * leaves the period out means the default period, so the whole history has to
 * be able to say that it is the whole history rather than say nothing.
 *
 * @returns {{from: string, to: string}}
 */
export function rangeFor(preset, { last, first }) {
  if (!(preset in PRESETS)) throw new Error(`no preset "${preset}"`);
  const days = PRESETS[preset];
  if (days === null) return { from: first, to: last };
  const start = at(last) - days * MS_PER_DAY;
  // A preset longer than the data is the whole range, not a date before the
  // first block: "4Y" on a two-year dataset should select what exists.
  return { from: asDay(Math.max(start, at(first))), to: last };
}

/**
 * Which preset a range corresponds to, or null if it matches none. Used to
 * light the right button after a zoom or after reading a link.
 */
export function presetFor(range, bounds) {
  for (const preset of PRESET_NAMES) {
    const candidate = rangeFor(preset, bounds);
    if (candidate.from === (range.from ?? null) && candidate.to === (range.to ?? null)) {
      return preset;
    }
  }
  return null;
}

/** The days a range actually covers, for choosing the level of detail. */
export function spanDays(range, bounds) {
  const from = range.from ?? bounds.first;
  const to = range.to ?? bounds.last;
  return (at(to) - at(from)) / MS_PER_DAY;
}
