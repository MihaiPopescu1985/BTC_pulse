// The site's front door, which is served from the repository root rather than
// from this directory: GitHub Pages publishes the repository, so `/index.html`
// is the first thing anyone or anything arriving at the site is given.
//
// It reaches down into `datasets/` where a viewer page reaches up, which is
// why the paths here are built from `DATASET_FILES` and not from `DATASETS`.
//
// **What this file does not do is as deliberate as what it does.** It does not
// write the dataset list. Spike 10.1 watched agents reach the site and find
// nothing: the addresses existed only inside `data.js`, so reading the page
// meant reading three JavaScript files first. A list this module rendered
// would repeat that mistake in a new place -- the markup would be empty to
// anything that does not run scripts, which is most of what this phase is
// for. So the descriptions and the addresses are written in `index.html`,
// where a plain fetch can see them.
//
// What is left is the one thing that must not be typed: how much history
// there is. A count written into a page is wrong by tomorrow, and this page
// exists to be believed by readers who cannot check it.

import {
  DATASET_FILES,
  completeDays,
  coverage,
  fetchDataset,
  readAmounts,
  readPrice,
  readTxSize,
  utcDay,
} from "./data.js";
import { installTheme } from "./theme.js";

/** Which file each figure on the page is read from, and what parses it.
 *
 * The key is the suffix of the element it fills, so the page and this list
 * cannot drift apart silently: a renamed element simply stops being filled,
 * and the test notices.
 *
 * `rows` and not the reader itself, because the three readers do not agree on
 * what they return: two give an array of days, and `readTxSize` gives
 * `{labels, rows}`, having labels to report as well. Calling them uniformly
 * silently handed an object to a function expecting an array, and the page
 * said the file could not be read. The difference is spelled out here rather
 * than smoothed over in `data.js`, where the shapes are what the charts want.
 */
export const COVERED = [
  { key: "amounts", file: DATASET_FILES.amounts, rows: (json) => readAmounts(json) },
  { key: "txSize", file: DATASET_FILES.txSize, rows: (json) => readTxSize(json).rows },
  { key: "price", file: DATASET_FILES.price, rows: (json) => readPrice(json) },
];

/** `6,555` -- grouped, because these are counts a person reads aloud. */
const grouped = new Intl.NumberFormat("en-GB");

/**
 * One dataset's coverage, read from the file itself.
 *
 * The day in progress is set aside the way every other page sets it aside. A
 * part-day counted as a whole one would make the front door disagree with the
 * dashboard about how much history there is, and a reader would have no way
 * to tell which of them was wrong.
 */
export async function coverageOf(entry, { today = utcDay(), read = fetchDataset } = {}) {
  const { json } = await read(`datasets/${entry.file}`);
  return coverage(completeDays(entry.rows(json), today, entry.file));
}

/** What the page prints under a dataset's name. */
export function coverageSays({ first, last, days }) {
  if (days === 0) return "no complete days yet";
  return `${grouped.format(days)} days, ${first} to ${last}`;
}

/**
 * Fill in every figure on the page, each dataset on its own.
 *
 * Separately rather than together, because a front door that fails whole is
 * worse than one that says which file it could not read: the rest of the page
 * is the directions somebody came here for, and they are still true.
 */
export async function mount(document, options = {}) {
  const results = await Promise.allSettled(
    COVERED.map((entry) => coverageOf(entry, options)),
  );
  let longest = { days: 0 };
  for (const [index, result] of results.entries()) {
    const slot = document.getElementById(`cover-${COVERED[index].key}`);
    if (!slot) continue;
    if (result.status === "rejected") {
      slot.textContent = "could not be read just now";
      continue;
    }
    slot.textContent = coverageSays(result.value);
    if (result.value.days > longest.days) longest = result.value;
  }

  const slab = document.getElementById("days");
  if (slab) slab.textContent = longest.days === 0 ? "—" : grouped.format(longest.days);
  const under = document.getElementById("days-under");
  if (under) under.textContent = longest.days === 0 ? "" : `${longest.first} to ${longest.last}`;
  return longest;
}

// In a browser this runs; under `node --test` there is no document, so the
// module imports cleanly and its functions above are tested directly. The
// other page modules are mounted against stubs instead, because they are
// wiring and the wiring is what breaks. This one has four lines of it.
if (typeof document !== "undefined") {
  installTheme(document.getElementById("theme"));
  await mount(document);
}
