import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

import { chartBlocks, deriveBeats, leadSentence, sections } from "../article-beats.js";

const ARTICLE = `---
title: A worked example
date: 2026-12-15
---

The opening, which leads. A second sentence the title card does not want.

## Shape

Setting it up, at some length.

Here is the distribution, with two curves over it.

\`\`\`chart
{"chart": "distribution"}
\`\`\`

What it shows, afterwards.

\`\`\`method
{"method": "shape"}
\`\`\`

## The answers

The thresholds below were written down before the analysis ran.
`;

test("the header is not part of the prose", () => {
  const { lede } = sections(ARTICLE);
  assert.doesNotMatch(lede, /title:/);
  assert.match(lede, /The opening, which leads/);
});

test("the sections are the ## headings, in order", () => {
  const { sections: found } = sections(ARTICLE);
  assert.deepEqual(found.map((one) => one.heading), ["Shape", "The answers"]);
});

// The line that introduces a figure is the one written just above it, not the
// one that opened the section several paragraphs earlier.
test("the lead is the first sentence of the last paragraph before the figure", () => {
  assert.equal(
    leadSentence("Setting it up.\n\nHere is the distribution, with two curves over it. And more."),
    "Here is the distribution, with two curves over it.",
  );
});

test("a colon introducing a figure is dropped once the prose is its caption", () => {
  assert.equal(leadSentence("The same distribution, on a log axis:"), "The same distribution, on a log axis");
});

test("prose with no paragraph has no lead rather than a broken one", () => {
  assert.equal(leadSentence("\n\n   \n"), "");
});

test("the title beat carries the header's title and the opening's first sentence", () => {
  const [first] = deriveBeats(ARTICLE, { title: "A worked example" });
  assert.equal(first.kind, "title");
  assert.equal(first.heading, "A worked example");
  assert.equal(first.line, "The opening, which leads.");
});

// A section making a point with a figure is the narrative; a section with none
// is apparatus, and its prose tends to point at the page it is printed on.
test("only a section that carries a figure becomes a beat", () => {
  const beats = deriveBeats(ARTICLE, { title: "A worked example" });
  assert.deepEqual(beats.map((one) => one.kind), ["title", "figure"]);
  assert.equal(beats[1].heading, "Shape");
  assert.equal(beats[1].line, "Here is the distribution, with two curves over it.");
  assert.equal(beats[1].chart.trim(), '{"chart": "distribution"}');
});

test("a method block is not a figure and does not become a beat", () => {
  const beats = deriveBeats(ARTICLE, { title: "A worked example" });
  assert.equal(beats.filter((one) => one.kind === "figure").length, 1);
});

test("a section drawing two figures introduces each with its own line", () => {
  const two = `---\ntitle: t\n---\n\nOpen.\n\n## Both\n\nThe first one:\n\n`
    + '```chart\n{"chart": "price"}\n```\n\nAnd the second:\n\n'
    + '```chart\n{"chart": "amounts"}\n```\n';
  const beats = deriveBeats(two, { title: "t" });
  assert.deepEqual(beats.slice(1).map((one) => one.line), ["The first one", "And the second"]);
  assert.deepEqual(
    beats.slice(1).map((one) => JSON.parse(one.chart).chart),
    ["price", "amounts"],
  );
});

// An article may show a chart block as an example of one. A shown block is
// prose about a figure, and no more a beat than it is a chart on the page.
test("a chart block shown inside a longer fence is not a figure", () => {
  const shown = "You write it like this:\n\n~~~~\n```chart\n{\"chart\": \"price\"}\n```\n~~~~\n\n"
    + "And here is a real one:\n\n```chart\n{\"chart\": \"bands\"}\n```\n";
  const found = chartBlocks(shown);
  assert.equal(found.length, 1);
  assert.equal(JSON.parse(found[0].spec).chart, "bands");
});

test("an unclosed fence swallows no figure that follows it", () => {
  assert.deepEqual(chartBlocks("```text\nnot closed\n\n```chart\n{\"chart\": \"price\"}\n"), []);
});

test("an article with no sections is still one title beat", () => {
  const beats = deriveBeats("---\ntitle: t\n---\n\nJust prose.\n", { title: "t" });
  assert.deepEqual(beats.map((one) => one.kind), ["title"]);
});

// --- against the articles in the repository ----------------------------------

const DIR = new URL("../../articles/", import.meta.url);
const SLUGS = readdirSync(DIR, { withFileTypes: true })
  .filter((entry) => entry.isDirectory() && !entry.name.startsWith("_") && !entry.name.startsWith("."))
  .map((entry) => entry.name);

// Derived beats are what lets a published article be presented without being
// edited, so every article has to yield a usable sequence as it stands.
test("every article yields a title beat and a line for each of its figures", () => {
  for (const slug of SLUGS) {
    const source = readFileSync(new URL(`${slug}/article.md`, DIR), "utf8");
    const beats = deriveBeats(source, { title: slug });
    assert.equal(beats[0].kind, "title", `${slug} has no title beat`);
    assert.ok(beats[0].line.length > 0, `${slug}: the title card has no line`);
    for (const beat of beats.slice(1)) {
      assert.ok(beat.line.length > 0, `${slug}: a figure of "${beat.heading}" has no line`);
      assert.doesNotMatch(
        beat.line,
        /\b(above|below)\b/,
        `${slug}: "${beat.heading}" points at the page it is printed on`,
      );
      assert.doesNotThrow(() => JSON.parse(beat.chart), `${slug}: a beat's chart is not JSON`);
    }
  }
});
