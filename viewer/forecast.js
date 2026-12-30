// The chances two fixed rules gave each day of travelling further than usual,
// and how well they did beside two that know less.
//
// The chances are read and never worked out here: one that is made after the
// day it is about proves nothing.

/** The first day that counts. The days before it are shown and not scored. */
export const SCORED_FROM = "2027-01-04";

const MS_PER_DAY = 86400000;
const at = (day) => Date.parse(`${day}T00:00:00Z`);
/** The last day of the first `days` that are scored. */
const endOf = (days) => new Date(at(SCORED_FROM) + (days - 1) * MS_PER_DAY).toISOString().slice(0, 10);

/** The only two days after which it is decided whether either rule works. */
export const DECIDED_AFTER = { constant: endOf(364), calendar: endOf(1092) };

const weekend = (day) => [0, 6].includes(new Date(at(day)).getUTCDay());

/** What each rule says of a day. The rivals are as fixed as the rules are. */
const FIRST = { name: "The first rule", chance: (row) => row.chance };
const RIVALS = [
  { name: "The calendar alone", chance: (row) => (weekend(row.date) ? 0.27 : 0.56) },
  { name: "The same chance every day", chance: () => 0.48 },
];

/** Why the first rule gave a day its chance, by the chance: it only has these four. */
const REASONS = {
  0.75: "a weekday after two wild weeks",
  0.41: "a weekday after two calm weeks",
  0.45: "a weekend day after two wild weeks",
  0.14: "a weekend day after two calm weeks",
};

/**
 * How each rule did on the scored days that are over.
 *
 * `miss` is the Brier score: the squared distance between the chance and what
 * happened, 1 or 0, averaged over the days. `right` is the share of days on the
 * right side of one half.
 *
 * All of them are scored on the same days, or they could not be compared. So
 * the second rule is left out where it has no chance for one of those days.
 *
 * @param {Array<{date: string, chance: number, further: boolean|null}>} rows the first rule's
 * @param {Array<{date: string, chance: number}>|null} second the second rule's
 * @returns {{days: number, last: string|null, rules: Array<{name: string, miss: number, right: number}>}}
 */
export function scoreOf(rows, second = null) {
  const scored = rows.filter((row) => row.date >= SCORED_FROM && row.further !== null);
  const chances = new Map((second ?? []).map((row) => [row.date, row.chance]));
  const rules = [
    FIRST,
    ...(scored.every((row) => chances.has(row.date))
      ? [{ name: "The second rule", chance: (row) => chances.get(row.date) }] : []),
    ...RIVALS,
  ];
  const mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;
  return {
    days: scored.length,
    last: scored.at(-1)?.date ?? null,
    rules: scored.length === 0 ? [] : rules.map(({ name, chance }) => ({
      name,
      miss: mean(scored.map((row) => (chance(row) - Number(row.further)) ** 2)),
      right: mean(scored.map((row) => Number((chance(row) > 0.5) === row.further))),
    })),
  };
}

/** The newest chance in a sentence or two, with the day spelled by `longDay`. */
export function describeForecast(rows, running, longDay) {
  const row = running ?? rows.at(-1);
  if (!row) return "";
  const chance = `${Math.round(row.chance * 100)}%`;
  const why = `It is ${REASONS[row.chance] ?? "a day the rule has no words for"}.`;
  if (running) {
    return `Today, ${longDay(row.date)}, has a ${chance} chance of travelling further than usual, up or down. ${why}`;
  }
  const then = {
    true: "It did travel further.", false: "It did not travel further.",
    null: "What it then did is not in this data yet.",
  }[row.further];
  return `${longDay(row.date)} had a ${chance} chance of travelling further than usual, up or down. ${then}`;
}

/** What the second rule says of the day `describeForecast` tells, if it says anything. */
export function describeSecond(rows, running, second) {
  const day = (running ?? rows.at(-1))?.date;
  const row = second.find((one) => one.date === day);
  if (!row) return "";
  return `The second rule ${running ? "gives" : "gave"} it ${Math.round(row.chance * 100)}%.`;
}

/** How many days the score rests on, and what it may be read as. */
export function describeScore({ days, last }, longDay) {
  if (days === 0) return `The score starts with ${longDay(SCORED_FROM)}. The days before it do not count.`;
  const over = days === 1 ? "One day is" : `${days.toLocaleString("en-GB")} days are`;
  const early = last < DECIDED_AFTER.constant ? " A few months say almost nothing." : "";
  return `${over} scored, from ${longDay(SCORED_FROM)} to ${longDay(last)}.${early}`;
}
