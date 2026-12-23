// The entry text prepared for lists that other people maintain.
//
// These files are the only thing in this repository written to be published
// somewhere nobody here can edit it. An entry on a list with thirty thousand
// stars is read by people who will never see this repository, and a wrong
// claim in one cannot be fixed by a commit: the list is not ours, the merge
// is not ours, and the page is mirrored and indexed within the day.
//
// So the two claims that cost something are tested. The address has to be one
// this project actually publishes, and the price series -- which is Binance's
// and which this project licenses nothing over -- may not be mentioned on
// somebody else's list except in the exact terms the catalogue carries.

import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync, readdirSync } from "node:fs";

const repo = (path) => new URL(`../../${path}`, import.meta.url);
const read = (path) => readFileSync(repo(path), "utf8");

const HERE = "publish/listings";
const catalogue = JSON.parse(read("datasets/catalog.json"));
const price = catalogue.datasets.find((one) => one.file === "daily_price.json");

/** The format each list's parser expects, which is the list's rule and not ours. */
const FORMATS = {
  "awesome-bitcoin.md": {
    list: "https://github.com/igorbarinov/awesome-bitcoin",
    entry: /^\* \[[^\]]+\]\(https:\/\/[^)]+\) - .+\.$/,
  },
  "awesome-quant.md": {
    list: "https://github.com/wilsonfreitas/awesome-quant",
    entry: /^- \[[^\]]+\]\(https:\/\/[^)]+\) - (?:`[^`]+` )+- .+\.$/,
  },
};

const drafts = readdirSync(repo(HERE)).filter((name) => name !== "README.md");

/** The entry itself: the first fenced markdown block in a draft. */
function entryOf(name) {
  const found = read(`${HERE}/${name}`).match(/```markdown\n([^\n]+)\n```/);
  assert.ok(found, `${name} carries no entry line`);
  return found[1];
}

test("every draft is for a list this file knows the format of", () => {
  assert.deepEqual(drafts.sort(), Object.keys(FORMATS).sort());
});

test("every draft is named in the folder's README", () => {
  const readme = read(`${HERE}/README.md`);
  for (const name of drafts) {
    assert.ok(readme.includes(`\`${name}\``), `${name} is a draft nothing points at`);
    assert.ok(readme.includes(FORMATS[name].list.replace("https://github.com/", "")),
      `${name}'s list is not named in the README`);
  }
});

test("every entry matches the format its list parses", () => {
  for (const name of drafts) {
    const entry = entryOf(name);
    assert.match(entry, FORMATS[name].entry, `${name}: ${entry}`);
    assert.ok(!entry.includes("  "), `${name} has a double space its parser may trip on`);
    assert.equal(entry, entry.trimEnd(), `${name} has trailing whitespace`);
  }
});

/* A list entry is an address. If it is not one this project publishes, it is
 * either a typo nobody here will see fail or a page that has moved. */
test("every entry links where this project really is", () => {
  const published = new Set([
    catalogue.repository,
    catalogue.archive,
    ...catalogue.datasets.flatMap((one) => [
      one.urls.live, ...one.mirrors.map((mirror) => mirror.url),
    ]),
  ]);
  for (const name of drafts) {
    for (const url of entryOf(name).match(/https:\/\/[^)\s]+/g) ?? []) {
      assert.ok(published.has(url), `${name} links ${url}, which this project does not publish`);
    }
  }
});

/* The one claim that cannot be withdrawn. An entry that says "CC0" and names
 * the price series in the same breath is this project granting rights over
 * Binance's data, on a page it does not control. */
test("no entry offers the price series on this project's terms", () => {
  for (const name of drafts) {
    const entry = entryOf(name);
    const names = /binance|price/i.test(entry);
    if (names) {
      assert.ok(entry.includes(price.license_note),
        `${name} names the price series without carrying its terms`);
    } else {
      assert.ok(!/cc0/i.test(entry) || /on-chain/i.test(entry),
        `${name} offers CC0 without saying which data it means`);
    }
  }
});

/* The body is read by a maintainer deciding whether to merge, so where it
 * states the limitation it has to state it in the wording the project uses
 * everywhere else rather than a softened one. */
test("a draft that explains the licensing does so in the one wording", () => {
  for (const name of drafts) {
    // Flattened: the sentence wraps across lines and carries emphasis, and
    // neither changes what it says.
    const draft = read(`${HERE}/${name}`).replace(/[*_]/g, "").replace(/\s+/g, " ");
    if (!/binance/i.test(draft)) continue;
    assert.match(draft, /not covered by either licence|not covered by BTC_pulse/i,
      `${name} mentions Binance without saying what is not granted`);
  }
});

test("the README says how a list was judged maintained, and when", () => {
  const readme = read(`${HERE}/README.md`);
  assert.match(readme, /is:pr\+is:merged/, "the README does not give the check it used");
  assert.match(readme, /2026-12-22/, "the README does not date the check");
  for (const { list } of Object.values(FORMATS)) {
    assert.ok(readme.includes(list.replace("https://github.com/", "")));
  }
});
