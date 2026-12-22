// Builds the folder that goes to Hugging Face, from a named commit.
//
// Nothing here uploads anything. It writes a folder, and a person uploads it:
//
//     node publish/huggingface.mjs <commit>
//
// **The on-chain datasets only.** The price series is Binance's, republished
// here under their terms and not ours to give away; putting it on another host
// under a card that says `license: cc0-1.0` would be this project licensing
// data it does not hold the rights to. A test refuses it.
//
// The copy is taken at a commit rather than from the working tree, because the
// datasets grow every day and a copy on another host is a snapshot the moment
// it is uploaded. Naming the commit is what makes it checkable: every file
// here can be fetched from this repository at that commit and compared byte
// for byte, and the card says so.
//
// Two shapes of the same rows go in the folder. The published files go as this
// repository publishes them, which is what a reader comparing against the
// commit needs. Beside them are CSVs, because neither published file is
// loadable by Hugging Face as it stands -- one is a JSON object keyed by day
// and the other an array whose first element is a header row -- and a dataset
// nobody can preview or `load_dataset` is a dataset nobody uses. The
// conversion is mechanical and a test reads it back.
//
// Every file sits at the top, in one flat folder, because that is what an
// upload by hand produces: the first one put the published files in an
// `original/` subfolder and they arrived flat, leaving the card describing a
// layout that was not there. A folder whose shape only survives if whoever
// uploads it is careful is a folder with a claim in it that nothing checks.
// The CSVs are pinned by name in the card's `configs`, so nothing is guessed
// from the layout and the dataset viewer loads both.

import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";

const ROOT = new URL("../", import.meta.url);

/** Where the folder is written. Ignored by git, so a build left lying about
 * cannot stop the hourly sync, which halts on anything it did not expect. */
export const BUILD = new URL("publish/build/huggingface/", ROOT);

/** The files that go, and nothing else. */
export const EXPORTED = ["daily_amounts.json", "daily_tx_size.json"];

/** The one that does not, and the reason, which the card has to carry. */
export const WITHHELD = "daily_price.json";

const git = (...args) => execFileSync("git", args, {
  cwd: ROOT.pathname, encoding: "utf8", maxBuffer: 256 * 1024 * 1024,
});

/** A commit named any way git accepts, as the forty characters it really is. */
export function resolve(commit) {
  const full = git("rev-parse", `${commit}^{commit}`).trim();
  if (!/^[0-9a-f]{40}$/.test(full)) throw new Error(`${commit} is not a commit`);
  return full;
}

/** Whether the world can fetch that commit, which is what the card promises.
 *
 * Every link in the card is pinned to the commit, and a commit that exists
 * only in this checkout resolves for nobody. Both hosts serve any commit
 * GitHub has, on any branch -- checked, rather than assumed -- so being on a
 * remote branch is the whole bar, and `dev` clears it: it is merged and never
 * rebased, so a commit on it stays reachable.
 *
 * A stale `origin/*` makes this refuse a commit that has in fact been pushed.
 * That is the safe direction, and the message says the cure. */
export function pushed(commit) {
  return git("branch", "--remotes", "--contains", commit).trim() !== "";
}

/** One file, as this repository published it at that commit. */
export const fileAt = (commit, path) => git("show", `${commit}:${path}`);

/** A pinned address, which is what a reader checks this copy against. */
export const pinned = (commit, path) =>
  `https://cdn.jsdelivr.net/gh/MihaiPopescu1985/BTC_pulse@${commit}/${path}`;

/** A CSV field, quoted only where it has to be. */
const field = (value) => {
  const text = String(value);
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
};

const rows = (lines) => `${lines.map((line) => line.map(field).join(",")).join("\n")}\n`;

/**
 * The amounts, as a table.
 *
 * The published file is an object keyed by day, so it carries no column names
 * at all and the catalogue calls its two parts `(key)` and `(value)`. A CSV
 * needs a header, so one is given here: a *name* for a column whose *meaning*
 * stays where it has always been, in the catalogue and the JSON Schema beside
 * the data. The card prints both, so the two cannot be read apart.
 */
export const AMOUNT_COLUMNS = ["date", "output_value_btc"];

export function amountsCsv(json) {
  const totals = JSON.parse(json);
  const days = Object.keys(totals).sort();
  return rows([AMOUNT_COLUMNS, ...days.map((day) => [day, totals[day]])]);
}

/** The bands, as a table. Its header row is the file's own first element, so
 * these column names are the published ones and not a second set. */
export function bandsCsv(json) {
  return rows(JSON.parse(json));
}

export const TABLES = {
  "daily_amounts.json": { csv: "daily_amounts.csv", from: amountsCsv },
  "daily_tx_size.json": { csv: "daily_tx_size.csv", from: bandsCsv },
};

/** How many days a file covers, read from the file rather than stated. */
function coverageOf(bodies) {
  const days = Object.keys(JSON.parse(bodies["daily_amounts.json"])).sort();
  return { first: days[0], last: days[days.length - 1], days: days.length };
}

const bullets = (items) => items.map((line) => `- ${line}`).join("\n");

/** One dataset's columns, as the catalogue describes them. */
function columnsOf(entry, names) {
  return entry.fields.map((f, index) => {
    const name = names === null ? f.name : names[index];
    // A day is not measured in anything, and the catalogue's "date" is a kind
    // rather than a unit. Printing it as one reads as "in date".
    const unit = f.unit === "date" ? "" : `, in ${f.unit}`;
    return `\`${name}\` — ${f.what}${unit}.`;
  });
}

/**
 * The card: `README.md`, which is what Hugging Face shows and indexes.
 *
 * Its prose is the catalogue's, because the catalogue is where this project
 * describes its data and a second description would be free to drift from it.
 */
export function card(catalogue, { commit, coverage }) {
  const of = (file) => catalogue.datasets.find((entry) => entry.file === file);
  const amounts = of("daily_amounts.json");
  const bands = of("daily_tx_size.json");
  const price = of(WITHHELD);

  return `---
license: cc0-1.0
pretty_name: BTC Pulse — Bitcoin's daily on-chain history
tags:
${bullets(["bitcoin", "blockchain", "on-chain", "time-series", "open-data"]).replace(/^- /gm, "  - ")}
size_categories:
  - 1K<n<10K
configs:
  - config_name: daily_amounts
    data_files: daily_amounts.csv
  - config_name: daily_tx_size
    data_files: daily_tx_size.csv
---

# BTC Pulse — Bitcoin's daily on-chain history

${catalogue.about}

This copy covers **${coverage.days.toLocaleString("en-GB")} days, ${coverage.first} to ${coverage.last}**, taken at commit
\`${commit}\`.

## The two tables

### \`daily_amounts\`

${amounts.meaning}

${bullets(columnsOf(amounts, AMOUNT_COLUMNS))}

${amounts.day_boundary} Times are ${amounts.timezone}.

### \`daily_tx_size\`

${bands.meaning}

${bullets(columnsOf(bands, null))}

${bands.day_boundary} Times are ${bands.timezone}.

## Where it comes from, and how it is checked

${amounts.source} ${amounts.verification.compares}

## Worth knowing before you use it

${bullets([...amounts.surprises, ...bands.surprises])}

## What is not here

The project also publishes a daily price series, and it is deliberately absent
from this copy. ${price.license_note} It is not this project's to republish
under a licence, so it stays where it is served under the terms it came with.

## This copy, and the one it was taken from

A snapshot. The datasets grow every day, and the repository is the canonical
home — this folder is one commit of it, named above so that it can be checked
rather than trusted.

- The \`.json\` files are what the repository publishes, byte for byte, with
  their schemas beside them. The \`.csv\` files are the same rows in a shape
  this site can load, and are what the preview above reads.
- The originals at that commit:
${EXPORTED.map((file) => `  - [${file}](${pinned(commit, `datasets/${file}`)})`).join("\n")}
- What every column means, how each day is checked against a running node, and
  which days look odd and why:
  [catalog.json](${pinned(commit, "datasets/catalog.json")})
- The project: <${catalogue.repository}>

## Licence

The on-chain data here is dedicated to the public domain under CC0 1.0.
Citation is requested, not required. If you do cite it, please name the commit
above: the datasets grow, so the project's name alone does not identify the
numbers behind an answer, and forty characters do.
`;
}

/** Write the folder, and say what went into it. */
export function build(ref = "HEAD", { into = BUILD } = {}) {
  // Said here as well as in the list, because the list is one edit away from
  // being wrong and this is the claim that cannot be taken back once it is on
  // somebody else's host under a card offering CC0.
  if (EXPORTED.includes(WITHHELD)) {
    throw new Error(`${WITHHELD} is not this project's to republish under a licence`);
  }
  const commit = resolve(ref);
  if (!pushed(commit)) {
    throw new Error(
      `${commit} is on no remote branch, so every link in the card would resolve `
      + "for nobody. Push it, or `git fetch origin` if it is already pushed.",
    );
  }
  const bodies = Object.fromEntries(
    EXPORTED.map((file) => [file, fileAt(commit, `datasets/${file}`)]),
  );
  const catalogue = JSON.parse(fileAt(commit, "datasets/catalog.json"));
  const coverage = coverageOf(bodies);

  mkdirSync(into, { recursive: true });
  const written = [];
  const put = (name, body) => {
    writeFileSync(new URL(name, into), body);
    written.push({ name, bytes: Buffer.byteLength(body) });
  };

  for (const file of EXPORTED) {
    put(file, bodies[file]);
    put(file.replace(/\.json$/, ".schema.json"),
      fileAt(commit, `datasets/schema/${file.replace(/\.json$/, ".schema.json")}`));
    put(TABLES[file].csv, TABLES[file].from(bodies[file]));
  }
  put("README.md", card(catalogue, { commit, coverage }));
  return { commit, coverage, written, into };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const { commit, coverage, written, into } = build(process.argv[2] ?? "HEAD");
  for (const { name, bytes } of written) {
    console.log(`  ${name.padEnd(36)} ${bytes.toLocaleString("en-GB")} bytes`);
  }
  console.log(`${coverage.days} days to ${coverage.last}, at ${commit}`);
  console.log(`ready to upload from ${into.pathname}`);
}
