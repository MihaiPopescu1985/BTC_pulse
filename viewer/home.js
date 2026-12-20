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

/**
 * Fill in the one figure the page cannot state for itself.
 *
 * It used to show a line of coverage per dataset as well, and the loop that
 * filled those lines also chose this figure. When the dataset list moved to
 * the catalogue the slots went with it, the loop found nothing to fill, and
 * the figure silently became a dash -- on the live site, for as long as it
 * took somebody to look. So the figure is chosen from the data and written
 * afterwards: a page's key number must not depend on which other elements
 * happen to be present.
 *
 * Each dataset is still read on its own rather than together, because a front
 * door that fails whole is worse than one that is short a number: the rest of
 * the page is the directions somebody came here for, and they are still true.
 */
export async function mount(document, options = {}) {
  const results = await Promise.allSettled(
    COVERED.map((entry) => coverageOf(entry, options)),
  );
  const read = results.filter((one) => one.status === "fulfilled").map((one) => one.value);
  const longest = read.reduce((best, one) => (one.days > best.days ? one : best), {
    days: 0,
    first: null,
    last: null,
  });

  const slab = document.getElementById("days");
  if (slab) slab.textContent = longest.days === 0 ? "\u2014" : grouped.format(longest.days);

  // A dash alone cannot be told apart from a count of nothing, and the two
  // mean very different things on a page whose whole claim is that its
  // figures can be checked.
  const under = document.getElementById("days-under");
  if (under) {
    if (read.length === 0) under.textContent = "could not be read just now";
    else under.textContent = longest.days === 0 ? "" : `${longest.first} to ${longest.last}`;
  }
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
