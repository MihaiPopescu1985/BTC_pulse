import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { readPrice, readTxSize } from "../data.js";
import {
  ArticleError,
  checkArticle,
  evaluate,
  facts,
  findCitations,
  findClaims,
  render,
} from "../article-numbers.js";

const DATASETS = {
  price: [
    { date: "2017-08-17", open: 4261, high: 4485, low: 4200, close: 4285, volume: 1 },
    { date: "2026-12-12", open: 47000, high: 48000, low: 46000, close: 47625, volume: 1 },
  ],
  txSize: {
    labels: ["0-0.001 BTC", "1-10 BTC"],
    rows: [
      { date: "2017-08-17", counts: [25, 975] },
      { date: "2026-12-12", counts: [600, 400] },
      { date: "2020-01-01", counts: [0, 0] },
    ],
  },
};

const table = facts(DATASETS);

test("a citation is found and parsed", () => {
  const found = findCitations("the share was `=share(0-0.001 BTC, 2017-08-17)` then");
  assert.equal(found.length, 1);
  assert.equal(found[0].name, "share");
  assert.deepEqual(found[0].args, ["0-0.001 BTC", "2017-08-17"]);
});

test("ordinary code spans are left alone", () => {
  assert.deepEqual(findCitations("use `node --test` and `viewer/data.js`"), []);
});

test("a backticked span starting with = but malformed is reported, not skipped", () => {
  const [found] = findCitations("here is `=share 2017-08-17` in the text");
  assert.match(found.error, /is not a call/);
});

test("close reads a day and formats it", () => {
  const { value, text } = evaluate("close", ["2026-12-12"], table);
  assert.equal(value, 47625);
  assert.equal(text, "$47,625");
});

test("share is a percentage of the day's transactions", () => {
  assert.equal(evaluate("share", ["0-0.001 BTC", "2017-08-17"], table).value, 2.5);
  assert.equal(evaluate("share", ["0-0.001 BTC", "2026-12-12"], table).text, "60.0%");
});

test("transactions totals the bands", () => {
  assert.equal(evaluate("transactions", ["2026-12-12"], table).value, 1000);
});

test("a day becomes prose", () => {
  assert.equal(evaluate("day", ["2026-12-12"], table).text, "12 December 2026");
});

test("a missing day throws rather than returning zero", () => {
  assert.throws(() => evaluate("close", ["2019-05-05"], table), ArticleError);
  assert.throws(() => evaluate("share", ["0-0.001 BTC", "1999-01-01"], table), ArticleError);
});

test("a band that does not exist throws", () => {
  assert.throws(() => evaluate("share", ["7-8 BTC", "2017-08-17"], table), /no band/);
});

test("a day with no transactions throws instead of dividing by zero", () => {
  assert.throws(() => evaluate("share", ["0-0.001 BTC", "2020-01-01"], table), /no transactions/);
});

test("an unknown function throws", () => {
  assert.throws(() => evaluate("median", ["x"], table), /no function/);
});

test("claims are read from the fenced block", () => {
  const claims = findClaims("text\n\n```claims\nshare(0-0.001 BTC, 2026-12-12) > 50\n# a note\n\n```\n");
  assert.equal(claims.length, 1);
  assert.equal(claims[0].operator, ">");
});

test("a claim that holds reports what it measured", () => {
  const { claims, failures } = checkArticle(
    "```claims\nshare(0-0.001 BTC, 2026-12-12) > 50\n```", table);
  assert.equal(claims[0].held, true);
  assert.equal(claims[0].measured, "60.0% > 50");
  assert.deepEqual(failures, []);
});

test("a claim that fails says what the data says instead", () => {
  const { failures } = checkArticle(
    "```claims\nshare(0-0.001 BTC, 2017-08-17) > 50\n```", table);
  assert.equal(failures.length, 1);
  assert.match(failures[0], /but 2\.5% > 50/);
});

test("two calls can be compared with each other", () => {
  const { claims } = checkArticle(
    "```claims\nclose(2026-12-12) > close(2017-08-17)\n```", table);
  assert.equal(claims[0].held, true);
});

test("a claim that is not a comparison is a failure, not a silent pass", () => {
  const { failures } = checkArticle("```claims\nshare(0-0.001 BTC, 2026-12-12)\n```", table);
  assert.equal(failures.length, 1);
  assert.match(failures[0], /not a comparison/);
});

test("a citation the datasets cannot answer is a failure", () => {
  const { failures } = checkArticle("on `=close(1980-01-01)` the price was", table);
  assert.match(failures[0], /no price for 1980-01-01/);
});

test("rendering replaces every citation with its value", () => {
  assert.equal(
    render("from `=close(2017-08-17)` to `=close(2026-12-12)`", table),
    "from $4,285 to $47,625",
  );
});

test("rendering puts the reason in the text when a citation fails", () => {
  assert.match(render("on `=close(1980-01-01)`", table), /\[no price for 1980-01-01\]/);
});

// The point of the whole mechanism: an article is checked against the data that
// is actually published, so a correction in datagen breaks a test rather than
// quietly making a sentence wrong.
test("the published datasets still support the article's claims", () => {
  const published = facts({
    price: readPrice(JSON.parse(readFileSync(new URL("../../datasets/daily_price.json", import.meta.url)))),
    txSize: readTxSize(JSON.parse(readFileSync(new URL("../../datasets/daily_tx_size.json", import.meta.url)))),
  });
  const article = readFileSync(new URL("fixtures/bands-article.md", import.meta.url), "utf8");
  const { citations, claims, failures } = checkArticle(article, published);
  assert.ok(citations.length >= 5, "the fixture should cite several numbers");
  assert.ok(claims.length >= 3, "the fixture should state several claims");
  assert.deepEqual(failures, []);
});
