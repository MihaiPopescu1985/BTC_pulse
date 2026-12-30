import { test } from "node:test";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

import { readForecast } from "../data.js";
import { DECIDED_AFTER, SCORED_FROM, describeForecast, describeScore, describeSecond, scoreOf } from "../forecast.js";

const day = (date) => `<${date}>`;
const row = (date, chance, further) => ({ date, chance, further });

test("the score starts on a Monday and is decided on the two days that were fixed", () => {
  assert.equal(SCORED_FROM, "2027-01-04");
  assert.equal(new Date(SCORED_FROM).getUTCDay(), 1);
  assert.deepEqual(DECIDED_AFTER, { constant: "2028-01-02", calendar: "2029-12-30" });
  // Whole weeks, so every weekday is in it as often as the others.
  for (const last of Object.values(DECIDED_AFTER)) assert.equal(new Date(last).getUTCDay(), 0);
});

test("the published catalogue names the same first day and the same four chances", () => {
  const { datasets } = JSON.parse(
    readFileSync(new URL("../../datasets/catalog.json", import.meta.url), "utf8"));
  const said = datasets.find((one) => one.file === "daily_range_forecast.json").surprises.join(" ");
  assert.ok(said.includes(`scored from ${SCORED_FROM}`));
  for (const [chance, why] of [["0.75", "a weekday after wild"], ["0.41", "a weekday after calm"],
    ["0.45", "a weekend day after wild"], ["0.14", "a weekend day after calm"]]) {
    assert.ok(said.includes(`${chance} for ${why} weeks`), chance);
    assert.ok(describeForecast([], row("2027-01-04", Number(chance), null), day)
      .endsWith(`It is ${why.replace("after", "after two")} weeks.`), chance);
  }
});

test("only days that are over and scored count, each rule by its own chance", () => {
  const { days, last, rules } = scoreOf([
    row("2027-01-03", 0.45, true), // the day before the score starts
    row("2027-01-04", 0.75, true), // a Monday
    row("2027-01-09", 0.14, true), // a Saturday
    row("2027-01-10", 0.14, null), // over, and not known yet
  ]);
  assert.deepEqual([days, last], [2, "2027-01-09"]);
  const near = (value, expected) => assert.ok(Math.abs(value - expected) < 1e-12, `${value} ${expected}`);
  const [rule, calendar, same] = rules;
  near(rule.miss, (0.25 ** 2 + 0.86 ** 2) / 2);
  near(calendar.miss, (0.44 ** 2 + 0.73 ** 2) / 2);
  near(same.miss, 0.52 ** 2);
  assert.deepEqual(rules.map((one) => one.right), [0.5, 0.5, 0]);
});

test("the second rule is scored on the days of the first, or not at all", () => {
  const rows = [row("2027-01-03", 0.45, true), row("2027-01-04", 0.75, true), row("2027-01-05", 0.75, false)];
  const second = [row("2027-01-04", 0.8, true), row("2027-01-05", 0.4, false)];
  const { rules } = scoreOf(rows, second);
  assert.deepEqual(rules.map((one) => one.name),
    ["The first rule", "The second rule", "The calendar alone", "The same chance every day"]);
  assert.ok(Math.abs(rules[1].miss - (0.2 ** 2 + 0.4 ** 2) / 2) < 1e-12);
  assert.equal(rules[1].right, 1);
  // A day it has no chance for would be a day only the others are scored on.
  for (const missing of [second.slice(1), [], null]) {
    const names = scoreOf(rows, missing).rules.map((one) => one.name);
    assert.ok(!names.includes("The second rule"));
    assert.equal(names.length, 3);
  }
});

test("both rules are compared from the same first day, as the catalogue says", () => {
  const { datasets } = JSON.parse(
    readFileSync(new URL("../../datasets/catalog.json", import.meta.url), "utf8"));
  const said = datasets.find((one) => one.file === "daily_range_forecast_2.json").surprises.join(" ");
  assert.ok(said.includes(`scored from ${SCORED_FROM}, against the rule of daily_range_forecast.json`));
  assert.ok(said.includes("after 1,092 scored days"));
});

test("the second rule speaks of the same day as the first, or says nothing", () => {
  const today = row("2027-01-05", 0.75, null);
  const over = [row("2027-01-04", 0.41, true)];
  const second = [row("2027-01-04", 0.3349, true), row("2027-01-05", 0.7641, null)];
  assert.equal(describeSecond(over, today, second), "The second rule gives it 76%.");
  assert.equal(describeSecond(over, null, second), "The second rule gave it 33%.");
  assert.equal(describeSecond(over, today, second.slice(0, 1)), "");
  assert.equal(describeSecond([], null, second), "");
});

test("without a scored day there is no score rather than a division by none", () => {
  assert.deepEqual(scoreOf([row("2027-01-03", 0.45, true)]), { days: 0, last: null, rules: [] });
  assert.equal(describeScore(scoreOf([]), day),
    "The score starts with <2027-01-04>. The days before it do not count.");
  assert.match(describeScore({ days: 1, last: "2027-01-04" }, day), /^One day is scored/);
  assert.match(describeScore({ days: 1200, last: "2030-04-17" }, day),
    /^1,200 days are scored, from <2027-01-04> to <2030-04-17>/);
});

test("a day that is over is told as over", () => {
  assert.equal(describeForecast([], null, day), "");
  const said = (further) => describeForecast([row("2027-01-04", 0.41, further)], null, day);
  assert.equal(said(true),
    "<2027-01-04> had a 41% chance of travelling further than usual, up or down. It did travel further.");
  assert.match(said(false), /It did not travel further\.$/);
  assert.match(said(null), /not in this data yet\.$/);
});

test("a file of forecasts is refused by the day that is wrong", () => {
  const good = { date: "2027-01-04", chance: 0.41, further: null };
  assert.deepEqual(readForecast([good], "f"), [good]);
  assert.throws(() => readForecast({}, "f"), /must be an array/);
  assert.throws(() => readForecast([{ ...good, date: "x" }], "f"), /record 0: "x" is not a day/);
  assert.throws(() => readForecast([{ ...good, chance: 41 }], "f"), /2027-01-04: chance/);
  assert.throws(() => readForecast([{ ...good, further: 1 }], "f"), /2027-01-04: further/);
});
