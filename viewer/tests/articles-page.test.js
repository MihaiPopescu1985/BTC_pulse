import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

import { articleUrl } from "../articles.js";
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
    ["../articles/newer/", "../articles/older/"]);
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

/* That a page exists for every article is held where the pages are generated.
 * What is new here is the address: the listing used to link a shell that would
 * render whatever it was handed, and now it links a file that has to be there.
 * So the link is resolved the way a browser resolves it, from the page it is
 * written into, and the file it lands on is the thing checked. */
test("and the address it writes lands on a page that is there", () => {
  const index = JSON.parse(readFileSync(new URL("../../articles/index.json", import.meta.url), "utf8"));
  assert.ok(index.length > 0, "nothing is published, so this test is checking nothing");
  const listing = new URL("../articles.html", import.meta.url);
  for (const { slug } of index) {
    const page = new URL("index.html", new URL(articleUrl(slug), listing));
    assert.ok(existsSync(page), `${slug} is listed at an address with no page: ${page.pathname}`);
  }
});
