import { test } from "node:test";
import assert from "node:assert/strict";

import {
  ResultError, checkCitations, findCitations, format, readCitation, readResults, render, valueAt,
} from "../article-results.js";

const RESULTS = {
  meta: {
    dataset_commit: "1d757a8206342e15116049ee8c24834ed0a04729",
    first_day: "2017-08-17",
    last_day: "2026-12-13",
    n: 3406,
  },
  numbers: {
    excess_kurtosis: 15.751135493199005,
    largest_move_percent: -39.504847174120115,
    largest_move_day: "2020-03-12",
    days_beyond_4sd: 20,
    days_beyond_4sd_if_normal: 0.21574,
    highest_volatility: 2.1178,
    ljung_box_p: 3.4e-134,
    nothing: null,
  },
  charts: {
    volatility_30d: [["2017-09-16", 1.1839]],
    largest_moves: [
      { day: "2020-03-12", percent: -39.5, sd: -14.26 },
      { day: "2018-01-16", percent: -19.5, sd: -6.17 },
    ],
  },
};

const refuses = (run, pattern) => assert.throws(
  run,
  (error) => error instanceof ResultError && pattern.test(error.message),
  `accepted it`,
);

test("a citation is a key, and may ask for a format and a number of decimals", () => {
  assert.deepEqual(readCitation("#numbers.excess_kurtosis"),
    { key: "numbers.excess_kurtosis", format: null, digits: null });
  assert.deepEqual(readCitation("#numbers.excess_kurtosis 2"),
    { key: "numbers.excess_kurtosis", format: null, digits: 2 });
  assert.deepEqual(readCitation("#numbers.highest_volatility percent 1"),
    { key: "numbers.highest_volatility", format: "percent", digits: 1 });
  // The order of the two is not something an author should have to remember.
  assert.deepEqual(readCitation("#numbers.highest_volatility 1 percent"),
    { key: "numbers.highest_volatility", format: "percent", digits: 1 });
});

test("a citation that is not one is a failure, not a silent blank", () => {
  refuses(() => readCitation("#"), /names no result/);
  refuses(() => readCitation("#2bad"), /is not the name of a result/);
  refuses(() => readCitation("#numbers.a wat"), /"wat" is not a format/);
  refuses(() => readCitation("#numbers.a percent count"), /asks for two formats/);
  refuses(() => readCitation("#numbers.a 1 2"), /asks for decimals twice/);
  refuses(() => readCitation("#numbers.a percent 1 2"), /more than a result, a format/);
  refuses(() => readCitation("#numbers.a date 2"), /a date has no decimals/);
  refuses(() => readCitation("#numbers.a count 2"), /a count is whole/);
});

test("the value is looked up by its path, and a missing step says which", () => {
  assert.equal(valueAt("numbers.days_beyond_4sd", RESULTS), 20);
  assert.equal(valueAt("meta.last_day", RESULTS), "2026-12-13");
  refuses(() => valueAt("numbers.nope", RESULTS), /no "numbers.nope" \(numbers has no "nope"\)/);
  refuses(() => valueAt("figures.nope", RESULTS), /no "figures.nope"\./);
});

// Naming a whole section is a typo with a plausible-looking result otherwise:
// "[object Object]" in the middle of a sentence.
test("a section is not a figure", () => {
  refuses(() => valueAt("numbers", RESULTS), /is a section of the results, not a figure/);
  refuses(() => valueAt("charts.volatility_30d", RESULTS), /is a section of the results/);
});

// An analysis that measured ten of something wrote a list, and a sentence
// about the first of them has to be able to say so.
test("a citation may step into a list by position", () => {
  assert.equal(readCitation("#charts.largest_moves.0.day").key, "charts.largest_moves.0.day");
  assert.equal(valueAt("charts.largest_moves.0.day", RESULTS), "2020-03-12");
  assert.equal(valueAt("charts.largest_moves.1.sd", RESULTS), -6.17);
  assert.equal(render("`#charts.largest_moves.0.percent 1`", RESULTS), "-39.5");
  // A section of the results is still never a number, list or not.
  refuses(() => valueAt("charts.largest_moves.0", RESULTS), /is a section of the results/);
  refuses(() => valueAt("charts.largest_moves.2.day", RESULTS), /largest_moves has no "2"/);
  // The first step names a section, so it is never a position.
  refuses(() => readCitation("#0.day"), /is not the name of a result/);
});

// Only what the analysis wrote is reachable. Everything else a JavaScript
// object carries would resolve to something, and none of it was measured.
test("JavaScript's own furniture is not a figure", () => {
  refuses(() => valueAt("charts.largest_moves.length", RESULTS), /has no "length"/);
  refuses(() => valueAt("numbers.toString", RESULTS), /has no "toString"/);
  refuses(() => valueAt("numbers.constructor", RESULTS), /has no "constructor"/);
});

test("each format writes the value the way the sentence asked for it", () => {
  const written = (text) => render(`\`${text}\``, RESULTS);
  assert.equal(written("#numbers.excess_kurtosis 2"), "15.75");
  assert.equal(written("#numbers.largest_move_percent 1"), "-39.5");
  assert.equal(written("#numbers.days_beyond_4sd_if_normal 1"), "0.2");
  assert.equal(written("#numbers.largest_move_day date"), "12 March 2020");
  assert.equal(written("#meta.n count"), "3,406");
  assert.equal(written("#numbers.highest_volatility percent"), "212%");
  assert.equal(written("#numbers.ljung_box_p sci"), "3.4 × 10⁻¹³⁴");
  assert.equal(written("#numbers.ljung_box_p sci 2"), "3.40 × 10⁻¹³⁴");
});

// The analysis measured the value; how much of it to show is the sentence's
// business, so asking for nothing gives back what was measured.
test("a citation with no format is the value as the analysis wrote it", () => {
  assert.equal(render("`#numbers.excess_kurtosis`", RESULTS), "15.751135493199005");
  assert.equal(render("`#meta.first_day`", RESULTS), "2017-08-17");
});

test("a value that cannot be written the way it was asked for says so", () => {
  refuses(() => format("2020-03-12", { format: "percent" }, "k"), /cannot be written as a number/);
  refuses(() => format(15.75, { format: "date" }, "k"), /which is not a day/);
  refuses(() => format(null, { digits: 2 }, "k"), /cannot be written as a number/);
  refuses(() => format(15.75, { format: "count" }, "k"), /not a whole count/);
});

// An article explaining how a citation is written has to be able to show one.
// The page that does that explaining is in this repository, so this is not a
// hypothetical: inside a fence, a citation is being shown, not made.
test("a citation inside a fenced block is shown, not resolved", () => {
  const markdown = [
    "Live: `#numbers.excess_kurtosis 2`.",
    "",
    "```text",
    "An excess kurtosis of `#numbers.excess_kurtosis 2`, where a normal",
    "```",
    "",
    "After: `#meta.n count`.",
  ].join("\n");
  const written = render(markdown, RESULTS);
  assert.match(written, /Live: 15.75\./);
  assert.match(written, /After: 3,406\./);
  // The sample arrives at the reader as the author typed it.
  assert.match(written, /An excess kurtosis of `#numbers.excess_kurtosis 2`, where a normal/);
  // And it is not a citation, so nothing demands that it resolve.
  assert.deepEqual(findCitations(markdown).map((one) => one.key),
    ["numbers.excess_kurtosis", "meta.n"]);
});

// A key that is not in the results would otherwise fail the repository test
// for an article whose only mention of it is an example.
test("a sample key need not exist, and is never reported as missing", () => {
  const markdown = "```text\n`#numbers.nothing_like_this 2`\n```\n";
  assert.deepEqual(checkCitations(markdown, RESULTS).failures, []);
  assert.equal(render(markdown, RESULTS), markdown);
});

test("a tilde fence counts, and an unclosed one does not swallow the article", () => {
  assert.match(render("~~~\n`#numbers.nope`\n~~~\n", RESULTS), /`#numbers.nope`/);
  // No closing fence: the rest is prose, and a citation in it still resolves.
  assert.match(render("```\nopen\n\nThen `#meta.n count`.", RESULTS), /Then 3,406\./);
});

test("every citation in the prose is found, in the order it appears", () => {
  const found = findCitations("First `#numbers.a 1`, then `#numbers.b`, and `code` as usual.");
  assert.deepEqual(found.map((one) => one.key), ["numbers.a", "numbers.b"]);
  assert.deepEqual(found.map((one) => one.digits), [1, null]);
});

// A backticked span is ordinary code, and most of an article's backticks are.
test("only a span that starts with # is a citation", () => {
  assert.deepEqual(findCitations("`analysis.py`, `=close(2024-01-01)`, `--import-mode`"), []);
});

test("the failures name the citation and what was wrong with it", () => {
  const { citations, failures } = checkCitations(
    "Good `#numbers.days_beyond_4sd count`, bad `#numbers.nope`, worse `#numbers.a wat`.",
    RESULTS,
  );
  assert.equal(citations[0].shown, "20");
  assert.equal(failures.length, 2);
  assert.match(failures[0], /`#numbers.nope`: the results hold no/);
  assert.match(failures[1], /"wat" is not a format/);
});

// Rendering never throws: a reader is shown the problem where the figure was
// going to be, because a sentence with a hole in it is worse than one that
// says what is missing.
test("a failing citation is visible in the text rather than thrown", () => {
  assert.equal(render("It is `#numbers.nope`.", RESULTS),
    'It is [the results hold no "numbers.nope" (numbers has no "nope").].');
});

test("results without the three sections are refused", () => {
  assert.equal(readResults(RESULTS), RESULTS);
  refuses(() => readResults([1, 2]), /not a set of keys and values/);
  refuses(() => readResults({ numbers: {}, charts: {} }), /no "meta" section/);
  refuses(() => readResults({ meta: {}, charts: {} }), /no "numbers" section/);
  refuses(() => readResults({ meta: {}, numbers: {} }), /no "charts" section/);
});

// The commit and the last day are what make a result checkable; a results file
// that does not say them cannot be matched against the article that cites it.
test("the meta must say what the analysis was run against", () => {
  for (const field of ["dataset_commit", "first_day", "last_day", "n"]) {
    const { [field]: dropped, ...meta } = RESULTS.meta;
    refuses(() => readResults({ ...RESULTS, meta }), new RegExp(`meta says no "${field}"`));
  }
});
