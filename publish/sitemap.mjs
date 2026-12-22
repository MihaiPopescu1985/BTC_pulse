// Writes `sitemap.xml`: the pages of this site that are asked to be indexed.
//
// A sitemap is a claim about which URLs are pages, and on this site that is
// not the same as which URLs exist: most of what the viewer serves is a
// program, and says nothing to a reader who runs no script. So what is listed
// is what says what it says on its own -- the front door, the catalogue,
// `llms.txt`, and each published article at the folder that holds its working
// -- and the pages left out stay reachable from the front door's own markup.
// `publish/README.md` has the measurements that drew that line.
//
// Like the article pages, the file this writes is a document: generated
// offline, committed, and held to its sources by a test that regenerates it
// and fails on the first byte that differs. The fix when it fails is never to
// edit the file:
//
//     node publish/sitemap.mjs

import { readFileSync, writeFileSync } from "node:fs";

import { articleUrl, escaped, readIndex } from "../viewer/articles.js";

const ROOT = new URL("../", import.meta.url);

/** Where the file goes. The host serves the repository root as the site, and
 * a sitemap may only speak for the directory it sits in and below -- which
 * from here is the whole site. */
export const SITEMAP = new URL("sitemap.xml", ROOT);

/**
 * The site's own address, written out in full.
 *
 * Every `<loc>` in a sitemap is absolute: the file is read by something that
 * has not arrived yet, so there is nothing for a relative address to be
 * relative to. This is the one place in the repository that states the address
 * for pages. The catalogue states it for the data -- each dataset's `urls.live`
 * is this with `datasets/<file>` on the end -- and a test holds the two
 * together, so on the day the site moves, changing one of them alone is a
 * failure rather than a sitemap quietly naming a host nobody serves.
 */
export const SITE = "https://mihaipopescu1985.github.io/BTC_pulse/";

/** The pages that are not articles, in the order a reader meets them. */
const FIXED = ["", "viewer/catalog.html", "llms.txt"];

/**
 * The pages, with a `lastmod` on the articles and on nothing else.
 *
 * An article's day is the one date on this site that is a fact about the page
 * rather than about the last time somebody ran something: it is written down
 * already, a published article is frozen, and regenerating the markup does not
 * move it. A date from git cannot be held by a test at all, because this runs
 * before the commit it is part of; a date for the catalogue cannot be held
 * either, because the hourly sync rewrites that page. So they say nothing,
 * rather than nearly the right thing -- an engine uses `lastmod` only where it
 * is consistently accurate and ignores the element otherwise.
 * `publish/README.md` makes that argument in full. It is repeated here
 * because it is the decision on this page most likely to be undone by
 * somebody being helpful.
 */
export function entries() {
  const published = readIndex(
    JSON.parse(readFileSync(new URL("articles/index.json", ROOT), "utf8")),
  );
  return [
    ...FIXED.map((path) => ({ loc: `${SITE}${path}` })),
    // The listing's own function and the listing's own order, so the sitemap
    // cannot come to name an article at an address the site does not use.
    ...published.map(({ slug, date }) => ({
      loc: articleUrl(slug, { articles: `${SITE}articles/` }),
      lastmod: date,
    })),
  ];
}

/** The document. */
export function render(urls) {
  if (urls.length === 0) throw new Error("a sitemap has to name at least one page");
  for (const { loc } of urls) {
    // A sitemap speaks only for its own directory and below, and an engine
    // that finds a URL outside it may discard the whole file rather than the
    // one line. Cheap to check here, expensive to notice in a search console.
    if (!loc.startsWith(SITE)) throw new Error(`${loc} is not a page of ${SITE}`);
  }
  const body = urls.map(({ loc, lastmod }) => [
    "  <url>",
    `    <loc>${escaped(loc)}</loc>`,
    ...(lastmod === undefined ? [] : [`    <lastmod>${escaped(lastmod)}</lastmod>`]),
    "  </url>",
  ].join("\n"));
  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...body,
    "</urlset>",
    "",
  ].join("\n");
}

/** The whole file, from the repository as it stands. */
export function sitemap() {
  return render(entries());
}

/** The file, written. */
export function write() {
  const urls = entries();
  const xml = render(urls);
  writeFileSync(SITEMAP, xml);
  return { urls, xml };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const { urls, xml } = write();
  for (const { loc, lastmod } of urls) {
    console.log(lastmod === undefined ? loc : `${loc}  (${lastmod})`);
  }
  console.log(`${urls.length} pages, ${xml.length} bytes in sitemap.xml`);
}
