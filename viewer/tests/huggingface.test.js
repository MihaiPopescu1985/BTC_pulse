// The folder prepared for Hugging Face, and the record prepared for Zenodo.
//
// Nothing here uploads anything, and that is the point of testing it: by the
// time either is wrong it is on somebody else's host, under somebody else's
// index, and a wrong licence there is a wrong licence this project cannot take
// back. One claim matters more than all the others -- the price series is
// Binance's, and a card saying `license: cc0-1.0` over a copy of it would be
// this project giving away what it does not hold.

import test from "node:test";
import assert from "node:assert/strict";

import { mkdtempSync, readFileSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { execFileSync } from "node:child_process";

import {
  AMOUNT_COLUMNS, EXPORTED, WITHHELD, build, card, pinned, pushed, resolve,
} from "../../publish/huggingface.mjs";

const repo = (path) => new URL(`../../${path}`, import.meta.url);
const read = (path) => readFileSync(repo(path), "utf8");

// Built once, on the first test that needs it, rather than when this file is
// loaded: a generator that throws at import takes every test with it, and the
// failure is then reported against the file instead of against the claim.
const into = pathToFileURL(`${mkdtempSync(join(tmpdir(), "btc-hf-"))}/`);
let made = null;
const built = () => (made ??= build("HEAD", { into }));
const at = (name) => {
  built();
  return readFileSync(new URL(name, into), "utf8");
};
const everything = () => {
  built();
  return readdirSync(into);
};

const rowsOf = (csv) => csv.trimEnd().split("\n").map((line) => line.split(","));

test("the price series is not in the folder, under any name", () => {
  assert.ok(!EXPORTED.includes(WITHHELD));
  for (const name of everything()) {
    assert.ok(!name.includes("daily_price"), `${name} is the series this may not republish`);
  }
});

/* The catalogue sends a reader to the copy, so it may name one only for what
 * the folder really holds. */
test("the catalogue names a copy of exactly what is exported", () => {
  const copied = JSON.parse(read("datasets/catalog.json")).datasets
    .filter((entry) => entry.mirrors.length > 0).map((entry) => entry.file);
  assert.deepEqual(copied.sort(), [...EXPORTED].sort());
});

test("and the card says it is missing rather than leaving it unexplained", () => {
  const terms = JSON.parse(read("datasets/catalog.json")).datasets
    .find((entry) => entry.file === WITHHELD).license_note;
  const readme = at("README.md");
  assert.ok(readme.includes("## What is not here"));
  assert.ok(readme.includes(terms), "the card does not carry the terms verbatim");
});

test("the card offers CC0 and nothing wider", () => {
  const [, header] = at("README.md").split("---\n");
  assert.match(header, /^license: cc0-1\.0$/m);
  assert.doesNotMatch(header, /daily_price/);
});

/* The CSVs exist because neither published file is loadable as it stands: one
 * is an object keyed by day, the other an array whose first element is a
 * header row. They are a second shape of the same rows, so the thing worth
 * checking is that they are the same rows. */
test("the amounts CSV is the published file, read back", () => {
  const totals = JSON.parse(at("daily_amounts.json"));
  const [header, ...rows] = rowsOf(at("daily_amounts.csv"));

  assert.deepEqual(header, AMOUNT_COLUMNS);
  assert.equal(rows.length, Object.keys(totals).length);
  for (const [day, value] of rows) {
    assert.ok(day in totals, `${day} is in the CSV and not in the file`);
    assert.equal(Number(value), totals[day], day);
  }
  assert.deepEqual(rows.map(([day]) => day), [...Object.keys(totals)].sort(),
    "the days are not the file's days in order");
});

test("the bands CSV is the published file, read back", () => {
  const table = JSON.parse(at("daily_tx_size.json"));
  const rows = rowsOf(at("daily_tx_size.csv"));

  assert.equal(rows.length, table.length);
  // Including the header: the file's own first element is the CSV's header, so
  // these column names are the published ones rather than a second set.
  assert.deepEqual(rows[0], table[0]);
  for (let index = 1; index < rows.length; index += 1) {
    assert.deepEqual(rows[index].map(Number).slice(1), table[index].slice(1), rows[index][0]);
    assert.equal(rows[index][0], table[index][0]);
  }
});

test("the originals are the repository's bytes and not a rewriting of them", () => {
  for (const file of EXPORTED) {
    assert.equal(at(file), read(`datasets/${file}`),
      `${file} was changed on its way out`);
  }
});

test("every column a reader will meet is named in the card", () => {
  const readme = at("README.md");
  const header = rowsOf(at("daily_tx_size.csv"))[0];
  for (const name of [...AMOUNT_COLUMNS, ...header]) {
    assert.ok(readme.includes(`\`${name}\``), `the card never names ${name}`);
  }
});

/* A copy on another host is a snapshot, and a snapshot that does not say which
 * one it is cannot be checked against anything. */
test("the card names the commit the copy was taken at, in full", () => {
  assert.match(built().commit, /^[0-9a-f]{40}$/);
  assert.equal(built().commit, resolve("HEAD"));
  const readme = at("README.md");
  assert.ok(readme.includes(built().commit), "the card does not name its commit");
  assert.ok(readme.includes(`${built().coverage.first} to ${built().coverage.last}`));
});

/* Zenodo records one licence and this repository has three positions. It
 * states the most restrictive, so nothing in the archive is offered on easier
 * terms than it carries -- and the description has to give the other two,
 * because the record is where somebody will read them. */
test("the Zenodo record states the licence that grants least", () => {
  const record = JSON.parse(read(".zenodo.json"));
  assert.equal(record.license, "mit");
  assert.equal(record.access_right, "open");
  assert.ok(!JSON.stringify(record).includes("cc-zero"),
    "a record of an archive holding MIT code may not declare CC0");
  assert.ok(record.description.includes("CC0 1.0"), "the data's own terms are unstated");
});

test("and carries the price terms in the one wording", () => {
  const record = JSON.parse(read(".zenodo.json"));
  const terms = JSON.parse(read("datasets/catalog.json")).datasets
    .find((entry) => entry.file === WITHHELD).license_note;
  assert.ok(record.description.includes(terms),
    "a Zenodo archive holds the price file, and the record does not say on what terms");
});

/* Said in three files now, for three different readers. */
test("the Zenodo record agrees with the citation file about who and what", () => {
  const cff = read("CITATION.cff");
  const record = JSON.parse(read(".zenodo.json"));
  const family = cff.match(/family-names:\s*(.+)/)[1].trim();
  const given = cff.match(/given-names:\s*(.+)/)[1].trim();

  assert.deepEqual(record.creators, [{ name: `${family}, ${given}` }]);
  assert.ok(cff.includes(record.title), "the title is not the one the project cites itself by");
  // Only the keywords block: the file lists authors and licences the same way.
  const block = cff.match(/^keywords:\n((?: {2}- .+\n)+)/m)[1];
  const keywords = [...block.matchAll(/^ {2}- (.+)$/gm)].map((found) => found[1].trim());
  assert.deepEqual(record.keywords, keywords);
});

/* Every link in the card is pinned to the commit, so a copy taken at a commit
 * this checkout has not pushed is a page of dead links on somebody else's
 * host, where nobody here will see them. */
test("a commit the world cannot fetch is refused before anything is written", () => {
  const dangling = execFileSync("git", [
    "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "not on any branch",
  ], { cwd: new URL("../../", import.meta.url).pathname, encoding: "utf8" }).trim();

  assert.equal(resolve(dangling), dangling);
  assert.equal(pushed(dangling), false);
  // Its own folder: if this guard ever goes, the failure should be this test
  // and not every later one reading a folder built at the wrong commit.
  const elsewhere = pathToFileURL(`${mkdtempSync(join(tmpdir(), "btc-hf-"))}/`);
  assert.throws(() => build(dangling, { into: elsewhere }), /on no remote branch/);
  assert.deepEqual(readdirSync(elsewhere), [], "it wrote before it refused");
});

test("and the commit a card is built at is one of them", () => {
  assert.equal(pushed(built().commit), true);
  assert.ok(at("README.md").includes(pinned(built().commit, `datasets/${EXPORTED[0]}`)));
});

test("a card is built from the catalogue, so an unknown dataset is refused", () => {
  const catalogue = { about: "", repository: "", datasets: [] };
  assert.throws(() => card(catalogue, { commit: "a".repeat(40), coverage: built().coverage }));
});
