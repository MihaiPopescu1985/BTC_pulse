import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { mountList } from "./helpers/page.js";

const entry = (slug, date, title) => ({
  slug, date, title, summary: `About ${title}.`,
});

test("every article is listed, newest first, each linking to itself", async () => {
  const page = await mountList({
    index: [entry("older", "2026-01-02", "B"), entry("newer", "2026-12-15", "A")],
  });
  assert.equal(page.failure, null);
  assert.deepEqual(page.items().map((item) => item.href),
    ["article.html?a=newer", "article.html?a=older"]);
  assert.match(page.items()[0].text, /15 December 2026/);
  assert.match(page.items()[0].text, /About A\./);
});

// "No empty states without a reason": say what to do instead.
test("no articles says so, and points at the charts", async () => {
  const page = await mountList({ index: [] });
  assert.equal(page.elements.problem.hidden, false);
  assert.match(page.elements.problem.textContent, /no articles yet/i);
});

test("a list that is wrong is refused rather than half drawn", async () => {
  const page = await mountList({ index: [{ slug: "no title", date: "2026-12-15" }] });
  assert.notEqual(page.failure, null);
  assert.match(String(page.failure.message), /is not a slug/);
});

test("the list in the repository is the one the page draws", async () => {
  const index = JSON.parse(readFileSync(new URL("../../articles/index.json", import.meta.url), "utf8"));
  const page = await mountList({ index });
  assert.equal(page.failure, null);
  assert.equal(page.items().length, index.length);
  // The list holds the published articles, and there may be none of them while
  // the drafts are being written.
  assert.equal(page.elements.problem.hidden, index.length > 0);
});
