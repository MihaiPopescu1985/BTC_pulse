import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";

import { needsResults } from "../article-charts.js";
import { findBlocks as findMethodBlocks, readMethodSpec, sliceFunction } from "../article-method.js";
import { checkCitations, findCitations, readResults } from "../article-results.js";
import { ArticleError, VIEWER_FROM_ARTICLE, articleUrl, bylineOf, isSlug, parseArticle, pinLinks, pinnedHref, provenanceOf, questionNotePath, readIndex, resultsPath } from "../articles.js";

const SHA = "1d757a8206342e15116049ee8c24834ed0a04729";

const article = (header, body = "Some prose.\n") => `---\n${header}\n---\n${body}`;
const HEADER = [
  "title: A title",
  "date: 2026-12-15",
  "status: published",
  "summary: One sentence.",
  `data: ${SHA}`,
].join("\n");

const refuses = (text, pattern) => assert.throws(
  () => parseArticle(text, "x.md"),
  (error) => error instanceof ArticleError && pattern.test(error.message),
  `accepted ${JSON.stringify(text)}`,
);

test("the header is read and the prose is what follows it", () => {
  const { meta, body } = parseArticle(article(HEADER, "# Heading\n\nText.\n"));
  assert.deepEqual(meta, {
    title: "A title", date: "2026-12-15", status: "published", summary: "One sentence.", data: SHA,
  });
  assert.equal(body, "# Heading\n\nText.\n");
});

// The poster goes into a URL under the article's folder, so a name that can
// leave that folder is refused the way a slug that can is.
test("a poster is a bare image file in the article's own folder", () => {
  const { meta } = parseArticle(article(`${HEADER}\nvideo: dQw4w9WgXcQ\nposter: still.webp`));
  assert.equal(meta.poster, "still.webp");
});

test("a poster that could leave the folder, or is not an image, is refused", () => {
  for (const bad of ["../../secrets.png", "a/b.png", "still.svg", "still", ".still.png", "still.png.txt"]) {
    refuses(article(`${HEADER}\nvideo: dQw4w9WgXcQ\nposter: ${bad}`), /is not an image in this article's folder/);
  }
});

test("a poster with no video has nothing to stand in for", () => {
  refuses(article(`${HEADER}\nposter: still.webp`), /names a poster and no video/);
});

test("a video is optional and is an id, never a URL", () => {
  const { meta } = parseArticle(article(`${HEADER}\nvideo: dQw4w9WgXcQ`));
  assert.equal(meta.video, "dQw4w9WgXcQ");
  refuses(article(`${HEADER}\nvideo: https://youtu.be/dQw4w9WgXcQ`), /not a video id/);
});

test("an article with no header is refused rather than published untitled", () => {
  refuses("# Just prose\n", /no header/);
  refuses("---\ntitle: A title\n", /no header/);
});

test("every required field is required", () => {
  for (const missing of ["title", "date", "status", "summary"]) {
    const header = HEADER.split("\n").filter((line) => !line.startsWith(`${missing}:`)).join("\n");
    refuses(article(header), new RegExp(`no "${missing}"`));
  }
});

// A misspelt key would otherwise publish an article with no title at all.
test("a key the page does not know is a failure, not something to ignore", () => {
  refuses(article(`${HEADER}\ntilte: oops`), /"tilte" is not a header/);
});

test("a field given twice is a failure, because only one of them is meant", () => {
  refuses(article(`${HEADER}\ntitle: Another`), /given twice/);
});

test("the date is a day and the data is a full commit", () => {
  refuses(article(HEADER.replace("2026-12-15", "15 December")), /not a day/);
  refuses(article(HEADER.replace(SHA, SHA.slice(0, 7))), /not a commit/);
});

// A draft whose analysis has not run has no commit to name. Requiring one
// would be answered with a plausible sha, which is worse than an absence.
test("a draft need not name a dataset commit, and a published article must", () => {
  const without = HEADER.split("\n").filter((line) => !line.startsWith("data:")).join("\n");
  const { meta } = parseArticle(article(without.replace("published", "draft")));
  assert.equal(meta.data, undefined);
  refuses(article(without), /is published and names no "data" commit/);
  // Present but wrong is still refused, draft or not.
  refuses(
    article(`${without.replace("published", "draft")}\ndata: nope`),
    /"nope" is not a commit/,
  );
});

test("an article is a draft or it is published, and nothing else", () => {
  assert.equal(parseArticle(article(HEADER.replace("published", "draft"))).meta.status, "draft");
  refuses(article(HEADER.replace("published", "nearly")), /"nearly" is not draft or published/);
});

test("blank lines and comments in the header are allowed", () => {
  const { meta } = parseArticle(article(`# written by hand\n\n${HEADER}\n`));
  assert.equal(meta.title, "A title");
});

test("the index is checked and ordered newest first", () => {
  const entries = readIndex([
    { slug: "older", title: "B", date: "2026-01-01", summary: "s" },
    { slug: "newest", title: "A", date: "2026-12-15", summary: "s" },
    { slug: "also-newest", title: "C", date: "2026-12-15", summary: "s" },
  ]);
  assert.deepEqual(entries.map((one) => one.slug), ["also-newest", "newest", "older"]);
});

test("an index that is wrong is refused with the entry that is wrong", () => {
  const good = { slug: "a-slug", title: "T", date: "2026-12-15", summary: "s" };
  assert.throws(() => readIndex({}), /must be a list/);
  assert.throws(() => readIndex([{ ...good, slug: "Not A Slug" }]), /is not a slug/);
  assert.throws(() => readIndex([{ ...good, date: "yesterday" }]), /is not a day/);
  assert.throws(() => readIndex([{ ...good, summary: "" }]), /has no "summary"/);
  assert.throws(() => readIndex([good, good]), /listed twice/);
});

// The slug becomes a file name, so this is what stands between the URL and the
// rest of the server.
test("a slug is a slug, and nothing that walks out of the directory is one", () => {
  for (const bad of ["../../etc/passwd", "a/b", "a.md", "Caps", "-leading", "trailing-", "a--b", ""]) {
    assert.equal(isSlug(bad), false, `accepted ${bad}`);
    assert.throws(() => articleUrl(bad), ArticleError);
  }
  assert.equal(articleUrl("are-returns-random"), "../articles/are-returns-random/");
});

test("a link into the dashboard is pinned to the article's data", () => {
  assert.equal(
    pinnedHref("index.html?from=2017-08-17&to=2026-12-12&charts=bands", SHA),
    `index.html?from=2017-08-17&to=2026-12-12&charts=bands&data=${SHA}`,
  );
  assert.equal(pinnedHref("index.html", SHA), `index.html?data=${SHA}`);
});

test("a link that says its own data, or goes anywhere else, is left alone", () => {
  const pinned = `index.html?data=${"a".repeat(40)}`;
  assert.equal(pinnedHref(pinned, SHA), pinned);
  for (const href of ["explore.html?x=1", "https://example.com/index.html", "../index.html", "#section"]) {
    assert.equal(pinnedHref(href, SHA), href);
  }
});

test("without a commit nothing is pinned, rather than something being invented", () => {
  assert.equal(pinnedHref("index.html?from=2024-01-01", ""), "index.html?from=2024-01-01");
  assert.equal(pinnedHref("index.html", "not-a-commit"), "index.html");
});

test("every link in rendered HTML is pinned in one pass", () => {
  const html = '<p><a href="index.html?charts=bands">a chart</a> and '
    + '<a href="https://bitcoin.org">the protocol</a>.</p>';
  const pinned = pinLinks(html, SHA);
  assert.match(pinned, new RegExp(`href="index.html\\?charts=bands&amp;data=${SHA}"`));
  assert.match(pinned, /href="https:\/\/bitcoin.org"/);
});

// A Markdown renderer writes `a=1&b=2` into HTML as `a=1&amp;b=2`. Read
// without undoing that, the query gains a parameter called `amp;b`.
test("an escaped ampersand in a link survives being pinned", () => {
  const html = '<a href="index.html?charts=bands&amp;from=2024-01-01">x</a>';
  const pinned = pinLinks(html, SHA);
  assert.equal(
    pinned,
    `<a href="index.html?charts=bands&amp;from=2024-01-01&amp;data=${SHA}">x</a>`,
  );
  assert.doesNotMatch(pinned, /amp%3B|amp;from=.*amp;from/);
});

test("a link that is not pinned keeps the bytes it arrived with", () => {
  const html = '<a href="https://example.com/?a=1&amp;b=2">x</a>';
  assert.equal(pinLinks(html, SHA), html);
});

// ---- the articles in the repository ----------------------------------------

// `articles/` is a layer of its own at the root of the repository: one folder
// per article, holding its text and the analysis that produced its figures.
const ROOT = new URL("../../articles/", import.meta.url);
const INDEX = JSON.parse(readFileSync(new URL("index.json", ROOT), "utf8"));
// A folder whose name starts with `_` is not an article -- `_template` is the
// template every article is copied from. Nor is one starting with `.`, which
// belongs to a tool: `pytest articles` leaves a `.pytest_cache` here.
// Everything else is an article and is read as one, so a folder with no
// `article.md` in it fails here rather than being quietly skipped.
const FOLDERS = readdirSync(ROOT, { withFileTypes: true })
  .filter((entry) => entry.isDirectory() && !/^[_.]/.test(entry.name))
  .map((entry) => entry.name)
  .sort();
const ARTICLES = new Map(FOLDERS.map((slug) => [
  slug,
  parseArticle(readFileSync(new URL(`${slug}/article.md`, ROOT), "utf8"), `${slug}/article.md`),
]));
const PUBLISHED = FOLDERS.filter((slug) => ARTICLES.get(slug).meta.status === "published");

test("the index lists exactly the articles whose header says published", () => {
  // Both directions at once: a published article missing from the list is a
  // page nobody can reach, and a draft in the list is an unfinished article
  // presented as a finished one.
  assert.deepEqual(readIndex(INDEX).map((one) => one.slug).sort(), PUBLISHED);
});

test("every article in the repository has a header this page can read", () => {
  // parseArticle already ran on each of them, above: a header it cannot read
  // fails before any test does, which is the point.
  for (const slug of PUBLISHED) {
    const { meta, body } = ARTICLES.get(slug);
    assert.ok(body.trim().length > 0, `${slug} is published with no prose`);
    const listed = readIndex(INDEX).find((one) => one.slug === slug);
    // The list repeats the title and the date, so it can go out of step with
    // the article. This is what stops it.
    assert.equal(listed.title, meta.title, `${slug}: the index disagrees about the title`);
    assert.equal(listed.date, meta.date, `${slug}: the index disagrees about the date`);
  }
});

// What 10.6 added: the list says what each article asked and what it found, so
// a reader who does not run JavaScript and does not parse prose can still see
// it. Every one of those is a repetition of the article's own header, and each
// is held to it here.
test("the index repeats the question, the answer and the commit faithfully", () => {
  for (const slug of PUBLISHED) {
    const { meta } = ARTICLES.get(slug);
    const listed = readIndex(INDEX).find((one) => one.slug === slug);
    for (const key of ["question", "answer", "data"]) {
      assert.equal(listed[key], meta[key],
        `${slug}: the index disagrees with the header about "${key}"`);
    }
    assert.equal(listed.summary, meta.summary,
      `${slug}: the index disagrees with the header about the summary`);
  }
});

// An article that states a figure has results; one that measures nothing does
// not. Either way the list must agree with the folder, because a link to a
// file that is not there is worse than no link, and a missing link hides the
// one file an agent came for.
test("the index links results exactly when the article has them", () => {
  for (const slug of PUBLISHED) {
    const listed = readIndex(INDEX).find((one) => one.slug === slug);
    const there = existsSync(new URL(`${slug}/results.json`, ROOT));
    if (there) {
      assert.equal(listed.results, resultsPath(slug),
        `${slug} has results the index does not link`);
    } else {
      assert.equal(listed.results, undefined,
        `${slug} has no results, but the index links some`);
    }
  }
});

// Spike 10.7: four of six agents hunted for the convention behind a volatility
// figure. It is a sentence in QUESTION.md, the file was fetchable the whole
// time, and nothing linked it -- so two of them never found it. The link is
// the fix; this is what keeps it.
test("the index links the question note exactly when there is one", () => {
  for (const slug of PUBLISHED) {
    const listed = readIndex(INDEX).find((one) => one.slug === slug);
    const there = existsSync(new URL(`${slug}/QUESTION.md`, ROOT));
    if (there) {
      assert.equal(listed.question_note, questionNotePath(slug),
        `${slug} has a question note the index does not link`);
    } else {
      assert.equal(listed.question_note, undefined,
        `${slug} has no question note, but the index links one`);
    }
  }
});

// An article that measured something pre-registered what would count as an
// answer. Both files exist together or neither does.
test("an article with results has a question note", () => {
  for (const slug of PUBLISHED) {
    const listed = readIndex(INDEX).find((one) => one.slug === slug);
    if (listed.results === undefined) continue;
    assert.ok(listed.question_note,
      `${slug} committed results and links no question note`);
  }
});

// The answer is the one field with no other home: a title, a date and a commit
// are all checked against something that produced them, and a sentence saying
// what was found is not. So it is held to the shape instead -- present
// whenever there are results to have answered from, and a sentence rather than
// a fragment.
test("an article with results says what it found", () => {
  for (const slug of PUBLISHED) {
    const listed = readIndex(INDEX).find((one) => one.slug === slug);
    if (listed.results === undefined) continue;
    for (const key of ["question", "answer"]) {
      assert.ok(listed[key], `${slug} has results and no ${key}`);
      assert.ok(listed[key].length > 20, `${slug}: "${key}" is not a sentence`);
    }
    assert.ok(/[.?]$/.test(listed.question), `${slug}: the question does not end`);
    assert.ok(/\.$/.test(listed.answer), `${slug}: the answer does not end`);
  }
});

// Every figure an article cites is a key, not a number, so this cannot catch a
// mistyped digit -- there is none to mistype. What it catches is a key that
// names nothing, which would otherwise be found by the first reader.
test("every figure an article cites is in that article's own results", () => {
  for (const [slug, { meta, body }] of ARTICLES) {
    if (findCitations(body).length === 0 && !needsResults(body)) continue;
    const where = `${slug}/results.json`;
    const results = readResults(
      JSON.parse(readFileSync(new URL(where, ROOT), "utf8")),
      where,
    );
    const { failures } = checkCitations(body, results);
    assert.deepEqual(failures, [], `${slug}:\n  ${failures.join("\n  ")}`);
    // The header names the dataset commit the article was written against and
    // the results name the one the analysis ran at. If they disagree, the
    // prose is describing figures that came from other data than it says.
    assert.equal(results.meta.dataset_commit, meta.data,
      `${slug}: the header and the results disagree about the dataset commit`);
  }
});

// The code an article shows is cut out of the file that ran, so the two cannot
// drift apart -- but a name that no longer matches a function would be found
// by the first reader who opened the fold. This is that reader.
test("every function an article shows is in that article's own analysis", () => {
  for (const [slug, { body }] of ARTICLES) {
    // Read off the Markdown rather than the rendered HTML: the fences are the
    // same blocks, and nothing here renders anything.
    const asked = [...body.matchAll(/```method\n([\s\S]*?)```/g)]
      .map(([, source], index) => readMethodSpec(source, `${slug}: method block ${index + 1}`));
    if (asked.length === 0) continue;
    const source = readFileSync(new URL(`${slug}/analysis.py`, ROOT), "utf8");
    for (const { method } of asked) {
      // Throws with the name if it is not there, which is the assertion.
      const cut = sliceFunction(source, method, `${slug}/analysis.py`);
      assert.ok(cut.code.startsWith(`def ${method}`), `${slug}: ${method} was cut wrong`);
    }
  }
});

// findBlocks works on rendered HTML and the test above works on Markdown. They
// are the same blocks, and this is what says so.
test("a method block reads the same before and after it is rendered", () => {
  const json = '{"method": "shape"}';
  const html = `<pre><code class="language-method">${json.replace(/"/g, "&quot;")}\n</code></pre>`;
  assert.deepEqual(readMethodSpec(findMethodBlocks(html)[0].source), readMethodSpec(json));
});

// ---- what an article says about itself --------------------------------------
//
// This file stubs no DOM, so every test below is also the claim that these
// sentences can be written without a browser. A page that is built offline and
// a page built in the browser have to say the same words, and the only way to
// be sure of that is for one piece of code to decide them.

const kinds = (parts) => parts.map((part) => part.kind).join(" ");
const words = (parts) => parts.map((part) => part.text).join("");

test("the byline says when, against which data, and how to go and see it", () => {
  const { meta } = parseArticle(article(HEADER));
  const parts = bylineOf(meta);
  assert.equal(kinds(parts), "text code text link text");
  assert.match(words(parts), /^15 December 2026\./);
  const link = parts.find((part) => part.kind === "link");
  assert.equal(link.href, `index.html?data=${SHA}`);
  // The reader is shown a commit short enough to read, and the link carries
  // the whole of it, because a short sha is for eyes and not for fetching.
  assert.equal(parts.find((part) => part.kind === "code").text, SHA.slice(0, 7));
});

test("an article pinned to no commit offers no way to see data it never named", () => {
  const { meta } = parseArticle(article(HEADER.replace(`data: ${SHA}`, "status: draft")
    .replace("status: published\n", "")));
  const parts = bylineOf(meta);
  assert.equal(parts.filter((part) => part.kind === "link").length, 0);
  assert.match(words(parts), /Pinned to no dataset commit/);
});

test("a draft says so before it says anything else", () => {
  const { meta } = parseArticle(article(HEADER.replace("status: published", "status: draft")));
  const parts = bylineOf(meta);
  assert.equal(parts[0].kind, "strong");
  assert.equal(parts[0].text, "Draft.");
});

const MEASURED = { meta: { dataset_commit: SHA, n: 4321, last_day: "2026-12-14" } };
const LIVE = { coverage: { through: "2026-12-19" }, source: { host: "jsDelivr", commit: null } };
const FROZEN = { coverage: { through: "2026-12-16" }, source: { host: "this repository", commit: SHA } };

test("the provenance names a measurement only when one was made", () => {
  const offline = provenanceOf({ results: MEASURED });
  assert.match(offline, /computed offline/);
  assert.match(offline, /1d757a8/, "the commit the figures were measured at");
  assert.match(offline, /4,321 days ending 2026-12-14/);
  assert.doesNotMatch(offline, /read the published datasets/,
    "nothing was read live, so the reader is not told it was");
});

test("and names the live datasets only when the page really reads them", () => {
  const live = provenanceOf({ published: LIVE });
  assert.match(live, /end on 2026-12-19\. Served by jsDelivr\./);
  assert.doesNotMatch(live, /computed offline/);
});

test("an article may lean on both, and then both are named", () => {
  const both = provenanceOf({ results: MEASURED, published: LIVE });
  assert.match(both, /computed offline.*read the published datasets/s);
});

// An article that cites nothing and reads nothing has no provenance to state,
// and an empty sentence is what a page writes when there is nothing to say.
test("and an article standing on neither says nothing at all", () => {
  assert.equal(provenanceOf(), "");
  assert.equal(provenanceOf({ results: null, published: null }), "");
});

// ---- links written from a page that is not in viewer/ ----------------------
//
// Resolved the way a browser resolves them, against the page they were written
// into, because what is being checked is arithmetic about directories and a
// string comparison would only restate the arithmetic. The site root is in
// here too: on Pages the viewer sits under `/BTC_pulse/`, which is why none of
// these links can be absolute.

const resolved = (page, href) => new URL(href, `https://example.test/BTC_pulse/${page}`).pathname;
const IN_VIEWER = "viewer/article.html";
const IN_FOLDER = "articles/a-slug/index.html";

test("a prose link reaches the dashboard from the viewer and from an article's folder", () => {
  const written = "index.html?from=2017-08-17&charts=bands";
  assert.equal(
    resolved(IN_VIEWER, pinnedHref(written, SHA)),
    "/BTC_pulse/viewer/index.html",
  );
  assert.equal(
    resolved(IN_FOLDER, pinnedHref(written, SHA, { viewer: VIEWER_FROM_ARTICLE })),
    "/BTC_pulse/viewer/index.html",
  );
});

// The failure this guards is not a broken link. `index.html` from an article's
// own folder is that article, so a reader following "see it on the dashboard"
// would be handed the page they were already on, with a query it ignores, and
// nothing would report anything.
test("and does not quietly point back at the article it was written in", () => {
  const href = pinnedHref("index.html?charts=price", SHA, { viewer: VIEWER_FROM_ARTICLE });
  assert.notEqual(resolved(IN_FOLDER, href), `/BTC_pulse/${IN_FOLDER}`);
});

test("a link that already names its own commit is still sent to the dashboard", () => {
  const own = `index.html?charts=price&data=${"a".repeat(40)}`;
  const href = pinnedHref(own, SHA, { viewer: VIEWER_FROM_ARTICLE });
  assert.equal(resolved(IN_FOLDER, href), "/BTC_pulse/viewer/index.html");
  // What the article pinned is what it meant; this does not overrule it.
  assert.match(href, new RegExp(`data=${"a".repeat(40)}`));
});

test("a link out of the site is not rebased, from any depth", () => {
  for (const href of ["https://example.com/x", "../datasets/catalog.json", "#section"]) {
    assert.equal(pinnedHref(href, SHA, { viewer: VIEWER_FROM_ARTICLE }), href);
  }
});

test("every dashboard link in rendered prose is rebased at once", () => {
  const html = '<p><a href="index.html?charts=bands">one</a> and '
    + '<a href="index.html?charts=price">two</a> and <a href="https://x.test/">out</a></p>';
  const pinned = pinLinks(html, SHA, { viewer: VIEWER_FROM_ARTICLE });
  const hrefs = [...pinned.matchAll(/href="([^"]*)"/g)].map((found) => found[1]);
  assert.equal(hrefs.filter((href) => href.startsWith(VIEWER_FROM_ARTICLE)).length, 2);
  assert.equal(hrefs[2], "https://x.test/");
});

// An article's address is the folder that holds its working, and the page the
// host serves there is the article itself. The shell at `article.html?a=<slug>`
// still answers -- it is the address `llms.txt` published until now -- but it
// assembles the article in a browser, so it is not where a reader is sent.
test("the listing links to the folder the article lives in", () => {
  assert.equal(
    resolved("viewer/articles.html", articleUrl("a-slug")),
    "/BTC_pulse/articles/a-slug/",
  );
  // And from a page already inside the articles, should one ever link another.
  assert.equal(
    resolved(IN_FOLDER, articleUrl("a-slug", { articles: "../" })),
    "/BTC_pulse/articles/a-slug/",
  );
});

test("the byline's link to the data as it stood travels the same way", () => {
  const { meta } = parseArticle(article(HEADER));
  const link = (options) => bylineOf(meta, options).find((part) => part.kind === "link").href;
  assert.equal(resolved(IN_VIEWER, link()), "/BTC_pulse/viewer/index.html");
  assert.equal(
    resolved(IN_FOLDER, link({ viewer: VIEWER_FROM_ARTICLE })),
    "/BTC_pulse/viewer/index.html",
  );
});

// A page generated offline draws a snapshot that cannot move again, so it says
// which snapshot and names no host: nothing is being served to the reader
// looking at it, and "served by" would be a claim about a fetch that will
// never happen.
test("a page drawn from a pinned snapshot says so, and names no host", () => {
  const frozen = provenanceOf({ published: FROZEN });
  assert.match(frozen, /as they stood at commit 1d757a8, which end on 2026-12-16\./);
  assert.doesNotMatch(frozen, /Served by/);
  assert.doesNotMatch(frozen, /read the published datasets/);
});

// ---- who made it, and who accepted it ---------------------------------------
//
// The disclosure lived only in the git trailers, where a reader of the site
// would never find it. An article is frozen once published, so a header it
// does not carry at publication is one it can never carry.

test("the byline says who wrote it and who accepted it", () => {
  const { meta } = parseArticle(article(
    `${HEADER}\nwritten: Claude Opus 5\nreviewed: Mihai Popescu`,
  ));
  const said = bylineOf(meta).map((part) => part.text).join("");
  assert.match(said, /^15 December 2026, by Claude Opus 5, reviewed by Mihai Popescu\./);
});

// An unpublished article has not been accepted by anybody, and a byline saying
// it had would undo the one thing this header is for.
test("an article nobody has accepted claims no reviewer", () => {
  const { meta } = parseArticle(article(`${HEADER}\nwritten: Claude Opus 5`));
  const said = bylineOf(meta).map((part) => part.text).join("");
  assert.match(said, /by Claude Opus 5\./);
  assert.doesNotMatch(said, /reviewed/);
});

test("and one that says neither reads as it always did", () => {
  const { meta } = parseArticle(article(HEADER));
  assert.match(bylineOf(meta).map((part) => part.text).join(""), /^15 December 2026\. /);
});

// Free text, because a fixed vocabulary would have to be guessed now and be
// wrong later: "ai-written" does not say what wrote it.
test("who made it is said in whatever words are true of it", () => {
  for (const who of ["Claude Opus 5", "human", "Mihai Popescu and Claude Opus 5"]) {
    const { meta } = parseArticle(article(`${HEADER}\nwritten: ${who}`));
    assert.equal(meta.written, who);
  }
});

// Present and empty is worse than absent: it reads as an answer.
test("a header that is there and says nothing is refused", () => {
  for (const key of ["written", "reviewed"]) {
    assert.throws(
      () => parseArticle(article(`${HEADER}\n${key}:`)),
      (thrown) => thrown instanceof ArticleError && thrown.message.includes(key),
    );
  }
});

// The whole point is that the disclosure does not quietly lapse. A published
// article that names neither would publish anonymously, and nothing but this
// would notice.
test("every published article says who wrote it and who accepted it", () => {
  for (const slug of PUBLISHED) {
    const { meta } = ARTICLES.get(slug);
    assert.ok(meta.written, `${slug} does not say who wrote it`);
    assert.ok(meta.reviewed, `${slug} does not say who accepted it`);
  }
});
