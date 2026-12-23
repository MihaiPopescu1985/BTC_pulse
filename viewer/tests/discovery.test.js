// The record of whether this project can be found.
//
// Nothing here is generated, so nothing here fails on its own. What the file
// is worth is entirely in being comparable with itself a month later, and the
// two ways that goes wrong are both silent.
//
// A query gets reworded, because a later reader thinks of a better one, and
// every earlier count quietly stops measuring the same thing. Or a run omits
// the measure that had no number -- Search Console before it is registered --
// and a gap that meant "not taken" reads afterwards as nought. Both leave a
// file that looks fine and a series that has stopped meaning anything.

import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync } from "node:fs";

const repo = (path) => new URL(`../../${path}`, import.meta.url);
const read = (path) => readFileSync(repo(path), "utf8");

const record = read("discovery/README.md");

/** The six the roadmap row names. A run states every one of them. */
const MEASURES = [
  "Name-only searches",
  "Search Console impressions",
  "Bing impressions",
  "GitHub traffic",
  "Hugging Face downloads",
  "Zenodo views",
];

/** Each dated run, as a section under `## Runs`. */
function runs() {
  const body = record.split(/^## Runs$/m)[1];
  assert.ok(body, "the record has no Runs section");
  // `$` is per-line under /m, so the end of the file is spelled as "no
  // character follows" instead; with `$` the body stopped at the first newline.
  return [...body.matchAll(/^### (\d{4}-\d{2}-\d{2})\b([^]*?)(?=^### |^## |(?![^]))/gm)]
    .map(([, date, text]) => ({ date, text }));
}

/** The rows of a run's own table, as label -> value. */
function valuesOf(run) {
  const rows = [...run.text.matchAll(/^\| ([^|]+?) \| ([^|]*?) \|$/gm)];
  return new Map(rows.map(([, label, value]) => [label.trim(), value.trim()]));
}

test("the nine queries are nine, and numbered", () => {
  const block = record.match(/^## The nine queries$([^]*?)^\*\*The list is frozen/m);
  assert.ok(block, "the record does not list its queries");
  const queries = [...block[1].matchAll(/^(\d)\. `(.+)`$/gm)];
  assert.equal(queries.length, 9, "a run of nine queries needs nine queries");
  assert.deepEqual(queries.map(([, n]) => Number(n)), [1, 2, 3, 4, 5, 6, 7, 8, 9]);
  for (const [, , query] of queries) {
    assert.ok(query.trim().length > 0, "an empty query");
    assert.match(query, /BTC[_ ]?pulse/i,
      `"${query}" does not search the project's name, which is what configuration C is`);
  }
});

test("every query is distinct", () => {
  const queries = [...record.matchAll(/^\d\. `(.+)`$/gm)].map(([, q]) => q);
  assert.equal(new Set(queries).size, queries.length, "two of the nine are the same search");
});

test("there is at least one run, and its date is a day", () => {
  const dated = runs();
  assert.ok(dated.length >= 1, "the record holds no run");
  const dates = dated.map((run) => run.date);
  assert.equal(new Set(dates).size, dates.length, "two runs share a date");
  for (const date of dates) {
    assert.ok(!Number.isNaN(Date.parse(date)), `${date} is not a day`);
  }
});

/* The failure this catches: a run that simply leaves out the measure it had
 * no number for, so that later the absence reads as a nought. */
test("every run states every measure", () => {
  for (const run of runs()) {
    const values = valuesOf(run);
    for (const measure of MEASURES) {
      assert.ok(values.has(measure), `the ${run.date} run does not state "${measure}"`);
    }
  }
});

/* A measure is a count, or a stated reason there is no count. Never blank,
 * and never a dash on its own: "we did not look" and "we looked and it was
 * nought" are different readings and the file has to tell them apart. */
test("a measure is a number or a reason, never a blank", () => {
  for (const run of runs()) {
    for (const [measure, value] of valuesOf(run)) {
      if (!MEASURES.includes(measure)) continue;
      assert.ok(value.length > 0, `${run.date}: "${measure}" is blank`);
      assert.match(value, /^(\d|not )/,
        `${run.date}: "${measure}" says "${value}", which is neither a count nor a reason`);
    }
  }
});

/* The searches are counted out of nine because there are nine queries. A run
 * that says "0 of 7" has either dropped a query or miscounted, and both break
 * the series in a way that reads as a result. */
test("a run counts its searches out of nine", () => {
  for (const run of runs()) {
    const searches = valuesOf(run).get("Name-only searches");
    if (/^not /.test(searches)) continue;
    assert.match(searches, /^\d+ of 9$/,
      `${run.date}: "${searches}" is not a count out of the nine queries`);
    const [found] = searches.split(" of ");
    assert.ok(Number(found) <= 9, `${run.date}: ${found} of 9 is more than nine`);
  }
});

/* The record names two external records by their API address. If either id
 * drifts from what the catalogue and the citation file carry, a later run
 * measures somebody else's dataset and reports it as ours. */
test("the record reads the archive this project actually published", () => {
  const catalogue = JSON.parse(read("datasets/catalog.json"));
  const zenodo = record.match(/zenodo\.org\/api\/records\/(\d+)/);
  assert.ok(zenodo, "the record does not say where Zenodo views are read");
  assert.ok(read("CITATION.cff").includes(catalogue.archive.replace("https://doi.org/", "")),
    "the citation file and the catalogue name different archives");

  /* The version id in that address cannot be checked from here -- which
   * release a concept DOI resolves to is Zenodo's to say. So the run records
   * the concept DOI the API answered with, and that is what is checked: a run
   * that read somebody else's record reported somebody else's concept. */
  for (const run of runs()) {
    const concept = run.text.match(/concept DOI `(10\.5281\/zenodo\.\d+)`/);
    assert.ok(concept, `the ${run.date} run does not say which concept DOI it read`);
    assert.equal(`https://doi.org/${concept[1]}`, catalogue.archive,
      `the ${run.date} run read an archive the catalogue does not name`);
  }

  const mirrors = catalogue.datasets.flatMap((one) => one.mirrors.map((m) => m.url));
  const named = record.match(/huggingface\.co\/api\/datasets\/([\w-]+\/[\w-]+)/);
  assert.ok(named, "the record does not say where Hugging Face downloads are read");
  assert.ok(mirrors.some((url) => url.includes(named[1])),
    `the record reads ${named[1]}, which the catalogue does not list as a mirror`);
});

test("the record says it measures without tracking", () => {
  assert.match(record, /sets no cookies and makes no third-party requests/,
    "the record does not carry the constraint it is written under");
});
