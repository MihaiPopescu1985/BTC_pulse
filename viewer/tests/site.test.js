import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync, readdirSync } from "node:fs";

import { PAGES, headerOf, sourceOf } from "./helpers/page.js";

/* The three pages are one site, so the header has to be one header. When it
 * was not -- the theme button sat in the dashboard's control row and in the
 * other pages' header -- the dashboard's header was a line of text high and
 * the others were a button high, and everything below jumped down by the
 * difference as a reader moved between them. That is invisible to a test of
 * either page alone, which is why this one compares them. */

test("every page carries the same header", () => {
  const [first, ...rest] = PAGES;
  for (const page of rest) assert.equal(headerOf(page), headerOf(first), page);
});

test("the header names the page you are on, and that page alone", () => {
  for (const page of PAGES) {
    const html = headerOf(page);
    assert.ok(html.includes("Dashboard"), page);
    assert.ok(html.includes("Articles"), page);
    assert.ok(html.includes("Explorer"), page);
  }
});

test("the theme switch is in the header of every page", () => {
  for (const page of PAGES) assert.match(headerOf(page), /<button id="theme"/, page);
});

/* The reading pages fill the page, the way the dashboard does: moving between
 * them should not change how wide the site is. Everything below the header is
 * in one column so the article's type scale has somewhere to live -- it is
 * larger than the dashboard's, because a line this wide needs it. */
/* The dashboard's chart labels are written in index.html and the subtitles
 * beside them at runtime. That is how the bands came to be labelled "Share of
 * main-chain transactions" for a day after they had become counts: the
 * subtitle was updated, because something writes it, and the label was not,
 * because nothing does. Nothing sighted could see the difference either.
 *
 * So a label in the markup cannot be kept in step with the data, and says what
 * is plotted and never how. An empty one is a label the page writes, and the
 * page's own tests check what it writes there. This is every page rather than
 * the dashboard because the next stale label will be on whichever page nobody
 * was thinking about. */
test("no page's markup labels a chart with how it is drawn", () => {
  for (const page of PAGES) {
    const html = sourceOf(page);
    const labels = [...html.matchAll(/aria-label="([^"]*)"/g)].map((found) => found[1]);
    assert.equal(labels.length, (html.match(/aria-label\s*=/g) ?? []).length,
      `${page}: every label in it was read`);
    for (const label of labels) {
      assert.doesNotMatch(label, /logarithmic|linear|scale/i,
        `${page}: "${label}" says how the chart is drawn`);
      assert.doesNotMatch(label, /\bshare\b|percentage|per cent|%/i,
        `${page}: "${label}" says a proportion, and proportions go stale`);
    }
  }
});

test("a reading page holds its content in one column", () => {
  for (const page of ["articles.html", "article.html"]) {
    const html = readFileSync(new URL(`../${page}`, import.meta.url), "utf8");
    const inside = html.slice(html.indexOf("</header>"), html.indexOf("</div>\n  </div>"));
    assert.match(inside, /<div class="column">/, `${page} has no column`);
    for (const tag of ["<h1", '<p class="problem"', "<footer"]) {
      assert.ok(
        inside.indexOf(tag) > inside.indexOf('<div class="column">'),
        `${page}: ${tag} is outside the column`,
      );
    }
  }
});

// A page narrower than the dashboard is what this replaced, and a paragraph
// still measured for a 16px reading column is how it would come back.
test("nothing in the reading column is held to a narrower width", () => {
  const css = readFileSync(new URL("../articles.css", import.meta.url), "utf8");
  const rules = css.replace(/\/\*[\s\S]*?\*\//g, "").split("}");
  const narrowed = rules
    .filter((rule) => /max-width:\s*\d+ch/.test(rule) && !/\.what/.test(rule))
    .map((rule) => rule.trim());
  assert.deepEqual(narrowed, [], "a block in the column is measured narrower than the page");
  assert.match(css, /\.column p \{ max-width: none; \}/, "base.css measures every p at 66ch");
});

/* The explorer arrived with a stylesheet of its own that set --bg, --panel,
 * --muted and --accent at :root to values the rest of the site does not use.
 * Nothing was broken by it and nothing failed: the page simply looked like a
 * different product while sharing a header with the others, and it stayed that
 * way for as long as nobody opened the two side by side. These two say where a
 * colour is allowed to be written down, so the next stylesheet cannot bring
 * its own palette quietly. */

const sheets = () =>
  readdirSync(new URL("../", import.meta.url)).filter((name) => name.endsWith(".css"));

const sheetSource = (name) => readFileSync(new URL(`../${name}`, import.meta.url), "utf8");

test("no stylesheet but the tokens writes a colour", () => {
  for (const name of sheets()) {
    if (name === "tokens.css") continue;
    const css = sheetSource(name).replace(/\/\*[\s\S]*?\*\//g, "");
    const written = [
      ...css.matchAll(/#[0-9a-fA-F]{3,8}\b/g),
      ...css.matchAll(/\b(?:rgba?|hsla?)\([^)]*\)/g),
    ].map((found) => found[0]);
    assert.deepEqual(written, [], `${name}: a colour of its own, which the tokens cannot reach`);
  }
});

test("only the tokens file says what the site's tokens are", () => {
  const declared = (css) =>
    [...css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/(--[a-z0-9-]+)\s*:/g)]
      .map((found) => found[1]);
  const theirs = new Set(declared(sheetSource("tokens.css")));
  for (const name of sheets()) {
    if (name === "tokens.css") continue;
    const taken = declared(sheetSource(name)).filter((token) => theirs.has(token));
    // Redefining one is how a page keeps its own look while appearing to share
    // the site's: every component still reads --panel and still gets the wrong
    // colour. The answer is to delete the page's, never to rename the site's.
    assert.deepEqual(taken, [], `${name} redefines ${taken.join(", ")}`);
  }
});

test("every page's stylesheet reaches the tokens", () => {
  for (const page of PAGES) {
    const href = sourceOf(page).match(/<link rel="stylesheet" href="([^"]+)"/);
    assert.ok(href, `${page} links no stylesheet`);
    const seen = new Set();
    const reaches = (name) => {
      if (seen.has(name)) return false;
      seen.add(name);
      if (name === "tokens.css") return true;
      const imports = [...sheetSource(name).matchAll(/@import url\("([^"]+)"\)/g)];
      return imports.some((found) => reaches(found[1]));
    };
    assert.ok(reaches(href[1]), `${page}: ${href[1]} never reaches tokens.css`);
  }
});

/* Where each page would rather be found.
 *
 * One article answers at two addresses, the dashboard answers at one address
 * per window a reader has ever shared, and `/` and `/index.html` are two
 * spellings of the same page. None of that is a fault to fix -- a reader's URL
 * is not broken for tidiness -- but a search engine asked to choose between
 * them will choose, and a canonical is how it is told which one holds the
 * working.
 *
 * Relative rather than absolute, which Google would prefer: this site is
 * served from `/` on a local server and from `/BTC_pulse/` on the host, and a
 * canonical that is right in one of them would be wrong in the other. A
 * canonical that is wrong is worse than none.
 */
const CANONICAL = /<link rel="canonical" href="([^"]*)">/;
const repo = (path) => new URL(`../../${path}`, import.meta.url);

/** Every committed page of this site, as a path from the repository root. */
function sitePages() {
  const folders = readdirSync(repo("articles/"), { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && /^[a-z0-9-]+$/.test(entry.name))
    .map((entry) => `articles/${entry.name}/index.html`);
  assert.ok(folders.length > 0, "no article pages, so this is checking little");
  return ["index.html", ...PAGES.map((page) => `viewer/${page}`), ...folders];
}

/* The shell is the one page that cannot say it in its markup: one file serves
 * every article and which one is in the query, so a canonical written here
 * would name the same article whichever was being read. It is set where the
 * slug is known, and `article-page.test.js` is where that is checked. */
const ASSEMBLED = "viewer/article.html";

test("every page declares the address it would rather be found at", () => {
  for (const path of sitePages()) {
    if (path === ASSEMBLED) continue;
    const found = readFileSync(repo(path), "utf8").match(CANONICAL);
    assert.ok(found, `${path} declares no canonical`);
    // Resolved the way a browser resolves it: against the page it is written
    // in, which is the whole reason a relative one is safe here.
    const landed = new URL(found[1], repo(path));
    const file = landed.pathname.endsWith("/")
      ? `${landed.pathname}index.html`
      : landed.pathname;
    assert.equal(file, repo(path).pathname, `${path}: its canonical names another page`);
  }
});

test("and names a page, never a fragment and never a query", () => {
  for (const path of sitePages()) {
    if (path === ASSEMBLED) continue;
    const [, href] = readFileSync(repo(path), "utf8").match(CANONICAL);
    assert.ok(!href.includes("#"), `${path}: a canonical may not name a fragment`);
    assert.ok(!href.includes("?"), `${path}: a canonical may not carry a query`);
  }
});

test("the page that is handed its article in a query declares none in markup", () => {
  const html = readFileSync(repo(ASSEMBLED), "utf8");
  assert.doesNotMatch(html, CANONICAL,
    "the shell names one article for every article it serves");
});
