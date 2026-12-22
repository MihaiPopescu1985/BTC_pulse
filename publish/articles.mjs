// Writes each article's page: `articles/<slug>/index.html`.
//
// The page is the article, not a copy of one. It is markup a reader gets
// without running anything, generated here from the two files it is derived
// from -- `article.md` and the `results.json` beside it -- and committed, with
// a test that regenerates it and fails the moment the page and its sources
// disagree.
//
// The figures are drawn from the datasets **as they stood at the article's own
// commit**, read out of this repository's history rather than off a host. A
// published article is frozen, and its captions name a date range; a caption
// that described data still moving would stop being true within the hour, and
// the test holding the page to its sources would fail every time the sync ran.
//
// Nothing here writes a word of its own. Every sentence on the page is composed
// by the same modules the browser uses, which is the only way the two can be
// held to saying the same thing.

import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";

import {
  RESULT_CHARTS, chartBlocks, datasetSeries, needsDatasets, needsResults,
} from "../viewer/article-charts.js";
import { methodBlocks, needsSource } from "../viewer/article-method.js";
import { findCitations, readResults, render as renderResults } from "../viewer/article-results.js";
import {
  VIEWER_FROM_ARTICLE, articleUrl, bylineOf, escaped, isSlug, parseArticle, pinLinks,
  provenanceOf,
} from "../viewer/articles.js";
import { SITE } from "./site.mjs";
import { block as schemaBlock, pageNode } from "./structured-data.mjs";
import { DATASET_FILES, loadPublished } from "../viewer/data.js";
import { marked } from "../viewer/lib/marked.esm.js";

const ROOT = new URL("../", import.meta.url);
const ARTICLES = new URL("articles/", ROOT);
const SHELL = new URL("viewer/article.html", ROOT);

/** The width a figure is built for. The column is not known until a browser
 * has one, and nothing written offline depends on it: a caption says what a
 * figure shows, not how wide it is. */
const WIDTH = 640;

const git = (...args) => execFileSync("git", args, {
  cwd: new URL(".", ROOT).pathname, encoding: "utf8", maxBuffer: 64 * 1024 * 1024,
});

/**
 * The published datasets as they stood at one commit, read from this
 * repository rather than fetched.
 *
 * The clock is that commit's own date, because the page has to drop the day
 * that was still being written when the snapshot was taken -- the same day the
 * author's browser dropped -- and a clock of "now" would quietly add a day to
 * the page every time it was generated.
 */
async function pinnedData(commit) {
  const at = (file) => git("show", `${commit}:datasets/${file}`);
  const bodies = Object.fromEntries(
    Object.values(DATASET_FILES).map((file) => [file, JSON.parse(at(file))]),
  );
  const when = git("show", "--no-patch", "--format=%cI", commit).trim();
  const loaded = await loadPublished({
    clock: new Date(when),
    read: async (path) => ({ json: bodies[path.split("/").pop()], modified: null }),
  });
  // Said plainly, because the loader's own answer -- whichever host it would
  // have asked -- is not where this came from, and a page must not be built on
  // a claim about serving that nothing served.
  return { ...loaded, source: { host: "this repository", commit, modified: null } };
}

/**
 * The script that draws, and what it draws from.
 *
 * Written after the article rather than in the head: the page is complete
 * before this is reached, which is the order the page has to work in anyway.
 * The data is a JSON script block, not an attribute and not a global, so a
 * reader looking at the source sees exactly what the browser was given.
 */
function enrichment(figures) {
  return `  <script type="application/json" id="figures">${
    JSON.stringify(figures).replace(/</g, "\\u003c")
  }</script>\n`
    + `  <script type="module" src="${VIEWER_FROM_ARTICLE}article-live.js"></script>\n`;
}

/**
 * A specification with only the keys it actually states.
 *
 * A window nobody asked for comes back from the reader as `from: null`, which
 * means the same as not saying it -- but written out and read again it is a
 * `from` whose value is not a day, and the page refuses it. What is carried is
 * what was said.
 */
function stated(spec) {
  return Object.fromEntries(
    Object.entries(spec).filter(([, value]) => value !== null && value !== undefined),
  );
}

/** One byline part as the markup for it. */
function partHtml(part) {
  const text = escaped(part.text);
  if (part.kind === "text") return text;
  if (part.kind === "link") return `<a href="${escaped(part.href)}">${text}</a>`;
  return `<${part.kind}>${text}</${part.kind}>`;
}

/** An empty element in the shell, with something in it. */
function fill(html, id, inner) {
  const slot = new RegExp(`(<([a-z0-9]+)([^>]*\\bid="${id}"[^>]*)>)[\\s\\S]*?(</\\2>)`);
  if (!slot.test(html)) throw new Error(`the shell has no element with id="${id}"`);
  return html.replace(slot, (whole, open, tag, attrs, close) => `${open}${inner}${close}`);
}

/**
 * Every relative address in the shell, as it is reached from an article's
 * folder. A link or an asset written as a bare name means "beside this page",
 * and beside the shell is the viewer; beside the page being written is not.
 */
function rebased(html) {
  return html.replace(/\b(href|src)="([^"]*)"/g, (whole, what, where) => (
    /^(?:[a-z]+:|\/|#|\.)/.test(where) ? whole : `${what}="${VIEWER_FROM_ARTICLE}${where}"`
  ));
}

/** One article's page. */
export async function pageFor(slug, { source, results = null, analysis = null, published = null }) {
  const { meta, body } = parseArticle(source, `${slug}/article.md`);
  if (meta.video) {
    // The facade is a button and the markup behind it; a document cannot hold
    // the press. Refused rather than dropped, so the first article with a
    // video says so here instead of publishing without it.
    throw new Error(`${slug} names a video, which this generator cannot write yet`);
  }
  const cited = results === null ? body : renderResults(body, results);
  const written = pinLinks(marked.parse(cited), meta.data, { viewer: VIEWER_FROM_ARTICLE });
  const drawn = chartBlocks(written, {
    published, results, commit: meta.data, width: WIDTH, viewer: VIEWER_FROM_ARTICLE,
  });

  // What the browser needs to draw into the boxes the captions belong to, and
  // nothing else: the page's claim is already written, so this carries no
  // sentence and no number a reader could not already read.
  //
  // A chart of the datasets carries the data it draws. It is reduced first --
  // the one such figure here reads 474 kB of rows and draws a few hundred
  // buckets of them -- so the page holds what is shown rather than what it was
  // computed from, and a reader is never sent elsewhere for the evidence under
  // a caption.
  //
  // A chart of the article's own measurements carries none: those sit in the
  // `results.json` beside this page, which is already one file and already the
  // one thing allowed to read them.
  const drawable = drawn.figures.map((figure) => ({
    id: figure.id,
    spec: stated(figure.spec),
    ...(RESULT_CHARTS.includes(figure.spec.chart)
      ? {}
      : { series: datasetSeries(figure.spec, published) }),
  }));

  let html = rebased(readFileSync(SHELL, "utf8"));
  // The shell's own module builds a page out of a URL parameter. This page is
  // already built, and that module would run here only to decide it had been
  // handed no article and write "Not found" over one. What enriches a document
  // is not what assembles a page.
  html = html.replace(/\n?\s*<script type="module"[^>]*><\/script>/g, "");
  // The folder is the article's address, and this page is served at it. Worth
  // saying even so: the same article answers at `article.html?a=<slug>`, and
  // this page itself answers with `?present=16x9` on the end, which is the
  // same article in a different mode and not a second one. Relative, because
  // the page is served from `/` locally and `/BTC_pulse/` on the host.
  html = html.replace("  <title>", '  <link rel="canonical" href="./">\n  <title>');
  html = html.replace("<title>BTC Pulse</title>", `<title>${escaped(meta.title)} — BTC Pulse</title>`);
  html = fill(html, "title", escaped(meta.title));
  html = fill(html, "byline", bylineOf(meta, { viewer: VIEWER_FROM_ARTICLE }).map(partHtml).join(""));
  html = fill(html, "prose", methodBlocks(drawn.html, { source: analysis }));
  html = fill(html, "footnote", escaped(provenanceOf({ results, published })));
  // The same article said again for a reader that indexes rather than reads.
  // Published only: a draft is in no sitemap and linked from nowhere, and
  // structured data is a publication signal.
  if (meta.status === "published") {
    const node = pageNode(meta, {
      // The address the listing sends a reader to, made absolute, because this
      // is read by something that has not arrived yet.
      url: articleUrl(slug, { articles: `${SITE}articles/` }),
    });
    html = html.replace("</head>", `${schemaBlock(node)}</head>`);
  }
  html = html.replace("</body>", `${enrichment(drawable)}</body>`);
  return { html, meta, figures: drawn.figures.length, drawable: drawable.length };
}

/** What one article is built from, read off the disk. */
export async function sourcesOf(slug) {
  const beside = (name) => {
    try {
      return readFileSync(new URL(`${slug}/${name}`, ARTICLES), "utf8");
    } catch (thrown) {
      if (thrown.code === "ENOENT") return null;
      throw thrown;
    }
  };
  const source = beside("article.md");
  if (source === null) throw new Error(`${slug} has no article.md`);
  const { meta, body } = parseArticle(source, `${slug}/article.md`);

  // Asked for on the same terms the browser asks for them, so that an article
  // which cites nothing is built from nothing it does not cite.
  const wantsResults = findCitations(body).length > 0 || needsResults(body);
  const raw = wantsResults ? beside("results.json") : null;
  return {
    source,
    results: raw === null ? null : readResults(JSON.parse(raw), `${slug}/results.json`),
    analysis: needsSource(body) ? beside("analysis.py") : null,
    published: needsDatasets(body) ? await pinnedData(meta.data) : null,
  };
}

/** The article folders, in the order a listing would show them. */
export function slugs() {
  return readdirSync(ARTICLES, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && !entry.name.startsWith("_") && isSlug(entry.name))
    .map((entry) => entry.name)
    .sort();
}

/** Every article's page, written. */
export async function writeAll({ say = () => {} } = {}) {
  const written = [];
  for (const slug of slugs()) {
    const page = await pageFor(slug, await sourcesOf(slug));
    const where = new URL(`${slug}/index.html`, ARTICLES);
    writeFileSync(where, page.html);
    say(`${slug}: ${page.meta.status}, ${page.figures} figure(s), `
      + `${page.drawable} drawn here, ${page.html.length} bytes`);
    written.push(slug);
  }
  return written;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  await writeAll({ say: (line) => console.log(line) });
}
