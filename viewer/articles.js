// Articles: the header an article carries, the list of them, and the links out
// of one into the charts.
//
// An article is `articles/<slug>/article.md`, beside the analysis that
// produced its figures, with a header of `key: value` lines between two `---`
// rules. The header is what the article page needs before it has read a word
// of the prose: what to put in the title, when it was written, whether it is a
// draft, and -- once there is one -- which commit the data stood at. There is
// no build
// step, so nothing extracts this at publish time -- it is read in the browser,
// from the file itself.
//
// `articles/index.json` is the published list, because a static host cannot be
// asked what is in a directory. A draft is simply not in it, so the status in
// the header is the only place the answer lives. The list repeats the title and
// date, and a test holds it to the folders in both directions: a list that
// disagrees with the articles is worse than no list.

/**
 * Something in an article that the article has to fix: a header this page does
 * not know, a list that disagrees with the folders, a slug that is not one.
 * Named so the console says which layer refused -- the text, rather than the
 * datasets under it or the results beside it.
 */
export class ArticleError extends Error {
  constructor(message) {
    super(message);
    this.name = "ArticleError";
  }
}

const FRONT = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/;
const LINE = /^([a-z][a-z0-9_]*)\s*:\s*(.*)$/;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const SHA = /^[0-9a-f]{40}$/;
// A slug is a file name, and this is the only thing standing between a URL and
// the rest of the server: `a=../../etc/passwd` is a question somebody will ask.
const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/;
// YouTube's own id shape. An article names a video, never a URL: a URL is a
// place to send the reader, and that decision was made in 1.7, not per article.
const VIDEO = /^[A-Za-z0-9_-]{11}$/;
// A still from the video, served from the article's own folder. It is a bare
// file name for the same reason a slug is: it goes into a URL, and a name with
// a slash in it is a way out of that folder.
const POSTER = /^[a-z0-9][a-z0-9_-]*\.(png|jpe?g|webp|avif)$/;

const REQUIRED = ["title", "date", "status", "summary"];
// `data` is required of a published article and optional for a draft: a draft
// whose analysis has not run has no commit to name, and naming one anyway
// would be the page claiming the figures were checked against it.
//
// `question` and `answer` are each one line, and they are what a reader who is
// not a person comes for: the list can then say what an article asked and what
// it found without anybody parsing the prose for it. Optional, because an
// article that measures nothing asks no question and reports no finding --
// a page explaining how the site works is published on its text alone.
//
// `written` and `reviewed` say who made the article and who accepted it, in
// whatever words are true of it: a model, a person, or just "human". They are
// free text on purpose. A fixed vocabulary would have to be guessed at now and
// would be wrong later -- "ai-written" will not say what wrote it in a year --
// and an article is frozen once published, so a header it cannot carry today
// is one it can never carry.
//
// `reviewed` is optional because an unpublished article has not been accepted
// by anybody yet, and claiming it had would be the one thing this header is
// for undone.
const OPTIONAL = ["data", "video", "poster", "question", "answer", "written", "reviewed"];
// A draft may be incomplete, or not runnable at all. Publishing is what asks
// for the full shape, so the two are not the same word with a different tone.
const STATUS = ["draft", "published"];

export function isSlug(value) {
  return typeof value === "string" && SLUG.test(value);
}

/**
 * The header and the prose of one article.
 *
 * Throws on anything it cannot read. An article with a header the page had to
 * guess at is an article that will be published with the wrong date on it.
 *
 * @returns {{meta: Record<string, string>, body: string}}
 */
export function parseArticle(text, where = "the article") {
  const found = FRONT.exec(String(text));
  if (!found) throw new ArticleError(`${where} has no header between --- rules.`);

  const meta = {};
  for (const raw of found[1].split(/\r?\n/)) {
    const line = raw.trim();
    if (line === "" || line.startsWith("#")) continue;
    const parsed = LINE.exec(line);
    if (!parsed) throw new ArticleError(`${where}: "${line}" is not a "key: value" line.`);
    const [, key, value] = parsed;
    if (key in meta) throw new ArticleError(`${where}: "${key}" is given twice.`);
    if (!REQUIRED.includes(key) && !OPTIONAL.includes(key)) {
      // Not ignored: a misspelt `tilte` would silently publish an untitled
      // article, and the whole point of the header is that it is not guessed.
      throw new ArticleError(`${where}: "${key}" is not a header this page knows.`);
    }
    meta[key] = value.trim();
  }

  for (const key of REQUIRED) {
    if (!meta[key]) throw new ArticleError(`${where} has no "${key}".`);
  }
  if (!DAY.test(meta.date)) throw new ArticleError(`${where}: "${meta.date}" is not a day.`);
  if (!STATUS.includes(meta.status)) {
    throw new ArticleError(`${where}: "${meta.status}" is not ${STATUS.join(" or ")}.`);
  }
  if (meta.status === "published" && !meta.data) {
    throw new ArticleError(`${where} is published and names no "data" commit.`);
  }
  if (meta.data !== undefined && !SHA.test(meta.data)) {
    throw new ArticleError(`${where}: "${meta.data}" is not a commit.`);
  }
  for (const key of ["written", "reviewed"]) {
    // Present and empty is worse than absent: it reads as an answer.
    if (meta[key] !== undefined && meta[key] === "") {
      throw new ArticleError(`${where}: "${key}" is there and says nothing.`);
    }
  }
  if (meta.video !== undefined && !VIDEO.test(meta.video)) {
    throw new ArticleError(`${where}: "${meta.video}" is not a video id.`);
  }
  if (meta.poster !== undefined && !POSTER.test(meta.poster)) {
    throw new ArticleError(`${where}: "${meta.poster}" is not an image in this article's folder.`);
  }
  if (meta.poster !== undefined && meta.video === undefined) {
    throw new ArticleError(`${where} names a poster and no video for it to stand in for.`);
  }

  return { meta, body: String(text).slice(found[0].length) };
}

/**
 * `articles/index.json` -- the published articles -- checked and ordered newest
 * first.
 *
 * @returns {Array<{slug: string, title: string, date: string, summary: string}>}
 */
export function readIndex(payload, where = "articles/index.json") {
  if (!Array.isArray(payload)) throw new ArticleError(`${where} must be a list.`);
  const seen = new Set();
  const entries = payload.map((entry, index) => {
    const at = `${where} entry ${index}`;
    if (entry === null || typeof entry !== "object") throw new ArticleError(`${at} is not an entry.`);
    if (!isSlug(entry.slug)) throw new ArticleError(`${at}: "${entry.slug}" is not a slug.`);
    if (seen.has(entry.slug)) throw new ArticleError(`${at}: "${entry.slug}" is listed twice.`);
    seen.add(entry.slug);
    for (const key of ["title", "date", "summary"]) {
      if (typeof entry[key] !== "string" || entry[key] === "") {
        throw new ArticleError(`${at} has no "${key}".`);
      }
    }
    if (!DAY.test(entry.date)) throw new ArticleError(`${at}: "${entry.date}" is not a day.`);
    // Optional, and checked when present rather than when convenient: an
    // empty string here would list an article as having answered nothing.
    for (const key of ["question", "answer", "results", "question_note", "data"]) {
      if (entry[key] === undefined) continue;
      if (typeof entry[key] !== "string" || entry[key] === "") {
        throw new ArticleError(`${at} has an empty "${key}".`);
      }
    }
    if (entry.data !== undefined && !SHA.test(entry.data)) {
      throw new ArticleError(`${at}: "${entry.data}" is not a commit.`);
    }
    if (entry.results !== undefined && entry.results !== resultsPath(entry.slug)) {
      throw new ArticleError(
        `${at}: results are at ${resultsPath(entry.slug)}, not ${entry.results}.`,
      );
    }
    if (entry.question_note !== undefined
      && entry.question_note !== questionNotePath(entry.slug)) {
      throw new ArticleError(
        `${at}: the question note is at ${questionNotePath(entry.slug)},`
        + ` not ${entry.question_note}.`,
      );
    }
    return {
      slug: entry.slug, title: entry.title, date: entry.date, summary: entry.summary,
      question: entry.question, answer: entry.answer,
      results: entry.results, question_note: entry.question_note,
      data: entry.data,
    };
  });
  // Newest first, and by slug within a day so the order never depends on the
  // order the file happens to be written in.
  return entries.sort((a, b) => (a.date === b.date
    ? a.slug.localeCompare(b.slug)
    : b.date.localeCompare(a.date)));
}

/**
 * Where one article's results are, from the root of the repository.
 *
 * The index names this rather than the figures themselves. Only that article's
 * page may read its results, and an index that copied the numbers would be a
 * second copy of them, free to drift from the file the analysis wrote. What it
 * costs a reader is one more fetch; what it buys is that there is still only
 * one place a figure lives.
 */
export function resultsPath(slug) {
  if (!isSlug(slug)) throw new ArticleError(`"${slug}" is not a slug.`);
  return `articles/${slug}/results.json`;
}

/**
 * Where one article's question note is, from the root of the repository.
 *
 * Linked because spike 10.7 measured what it costs not to be. Four of six
 * agents went looking for the convention behind a volatility figure -- the
 * window, the denominator, the annualisation -- which `QUESTION.md` states in
 * a sentence. The file was fetchable the whole time and nothing pointed at it,
 * so two of them never found it and worked the convention out backwards from
 * two committed numbers instead. A note that pre-registers what would count as
 * an answer is worth as much to a reader checking the answer as to the author
 * who wrote it down.
 *
 * Optional, like the results: an article that measures nothing asks no
 * question, so it has no note to link.
 */
export function questionNotePath(slug) {
  if (!isSlug(slug)) throw new ArticleError(`"${slug}" is not a slug.`);
  return `articles/${slug}/QUESTION.md`;
}

/**
 * Where the viewer's own pages are, from a page in an article's folder.
 *
 * A link is not a fetch. A dataset's address could be resolved absolutely,
 * against the module asking for it, because it is only ever used while a
 * browser is running. A link is written into a file that is committed and then
 * served from two different roots -- `/BTC_pulse/` on Pages, `/` from a local
 * server -- so an absolute one would be wrong in one of the two. It stays
 * relative, and so the page holding it has to say where it is.
 *
 * The default everywhere is "", a page in `viewer/` beside the dashboard.
 * Getting this wrong from an article's folder is worse than a broken link:
 * `index.html` there is the article itself, so the reader is handed their own
 * page back with a query it ignores, and nothing anywhere says no.
 */
export const VIEWER_FROM_ARTICLE = "../../viewer/";

const longDay = (date) => new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

const whole = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });

/**
 * What an article says about itself under its title: when it was written,
 * whether it is finished, and which commit the data stood at.
 *
 * Returned as parts rather than as text or as markup, because the two places
 * that need it need different things -- one appends nodes, the other writes a
 * string -- and the words are the part that must not differ between them. A
 * part is `text`, `strong`, `code` or `link`; nothing here knows what any of
 * those is made of.
 *
 * @returns {Array<{kind: string, text: string, href?: string}>}
 */
export function bylineOf(meta, { viewer = "" } = {}) {
  const parts = [];
  // A draft is kept out of the list, not out of the repository, so its URL
  // works and gets shared. Saying so here is the difference between an
  // unfinished article and a wrong one.
  if (meta.status === "draft") {
    parts.push({ kind: "strong", text: "Draft." }, { kind: "text", text: " " });
  }
  // Who made it and who accepted it, before what it was made from. A reader
  // deciding whether to trust a page asks that first, and it costs a clause.
  const by = [
    meta.written ? `by ${meta.written}` : null,
    meta.reviewed ? `reviewed by ${meta.reviewed}` : null,
  ].filter((one) => one !== null).join(", ");
  const opening = by === "" ? `${longDay(meta.date)}. ` : `${longDay(meta.date)}, ${by}. `;

  if (meta.data) {
    parts.push(
      {
        kind: "text",
        text: `${opening}Written against the data as it stood at commit `,
      },
      { kind: "code", text: meta.data.slice(0, 7) },
      { kind: "text", text: ". " },
      {
        kind: "link",
        href: `${viewer}index.html?data=${meta.data}`,
        text: "See the charts as they were",
      },
      { kind: "text", text: "." },
    );
  } else {
    // No commit to name, so no link to the charts as they were. Offering one
    // anyway would point at today's data and say it was what the author saw.
    parts.push({
      kind: "text",
      text: `${opening}Pinned to no dataset commit: `
        + "nothing here has been computed from data this article named.",
    });
  }
  return parts;
}

/**
 * The provenance an article stands on, as the sentence under it.
 *
 * Two provenances, and an article may lean on either. A figure it cites was
 * measured once, offline, against the data named in its results; a figure it
 * computes is read out of the datasets as they stand. Each is named only where
 * it is true: an article that reads nothing live should not tell a reader its
 * figures come from data that is still moving, and one that cites nothing has
 * no offline measurement to point at.
 */
export function provenanceOf({ results = null, published = null } = {}) {
  return [
    results === null ? null
      : `The figures this article cites were computed offline from the datasets as `
        + `they stood at commit ${results.meta.dataset_commit.slice(0, 7)}, over `
        + `${whole.format(results.meta.n)} days ending ${results.meta.last_day}.`,
    // Drawn once, from a snapshot that cannot move again: a page generated
    // offline says which snapshot, and names no host, because nothing is being
    // served to a reader looking at it.
    published !== null && published.source.commit
      ? `The charts here are drawn from the datasets as they stood at commit `
        + `${published.source.commit.slice(0, 7)}, which end on ${published.coverage.through}.`
      : null,
    published !== null && !published.source.commit
      ? `Charts and any figure computed here read the published datasets, which end on `
        + `${published.coverage.through}. Served by ${published.source.host}.`
      : null,
  ].filter((part) => part !== null).join(" ");
}

/**
 * Where the articles are, from a page in `viewer/`.
 *
 * The counterpart of `VIEWER_FROM_ARTICLE`, and relative for the same reason:
 * a link is committed into a file served from two different roots.
 */
export const ARTICLES_FROM_VIEWER = "../articles/";

/**
 * Where one article is read: the folder that holds its working.
 *
 * The folder is the address because the page there is the article -- written
 * offline, prose and figures in the markup -- while `article.html?a=<slug>`
 * is a shell that assembles the same article in a browser. Both answer, and a
 * reader cannot tell them apart. A reader that does not run scripts can: the
 * folder serves 2,532 words of the pilot and the shell serves 20, which is the
 * whole of what this address decides.
 *
 * No `index.html` on the end. The host serves it for the folder, and the
 * shorter address is the one that goes in a citation.
 */
export function articleUrl(slug, { articles = ARTICLES_FROM_VIEWER } = {}) {
  if (!isSlug(slug)) throw new ArticleError(`"${slug}" is not a slug.`);
  return `${articles}${slug}/`;
}

/**
 * A link out of an article into the dashboard, pinned to the data the article
 * was written against.
 *
 * The author writes an ordinary link -- `index.html?from=…&to=…&charts=bands`
 * -- and the commit is added here. Nobody has to copy a sha into prose, and a
 * link cannot quietly come to point at data the sentence beside it was never
 * checked against.
 *
 * Only links into this viewer's own dashboard are touched. A link anywhere
 * else is a link, not a view of our data, and an article that pins its own
 * `data=` has said what it means and is left alone.
 */
export function pinnedHref(href, commit, { viewer = "" } = {}) {
  const [path, query = ""] = String(href).split("?");
  // Only a link into this viewer's own dashboard is touched. A link anywhere
  // else is a link, not a view of our data.
  if (path !== "index.html" && path !== "./index.html") return href;
  const where = `${viewer}index.html`;
  const params = new URLSearchParams(query);
  // An article that pinned its own `data=` has said what it means, and a
  // commit that is not one pins nothing -- but either way the link still has
  // to arrive at the dashboard rather than wherever `index.html` is from here.
  if (SHA.test(String(commit)) && !params.has("data")) params.set("data", commit);
  const search = params.toString();
  return search === "" ? where : `${where}?${search}`;
}

const ENTITY = { "&amp;": "&", "&#39;": "'", "&quot;": '"', "&lt;": "<", "&gt;": ">" };

/** Rendered HTML read back as the text it was written from. */
export function decoded(html) {
  return String(html).replace(/&(?:amp|#39|quot|lt|gt);/g, (entity) => ENTITY[entity]);
}

/** Text put into HTML, so that what it says is not read as what it is. */
export function escaped(text) {
  return String(text)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/**
 * The same, over rendered HTML: every href in it at once.
 *
 * An href in HTML is escaped -- Markdown's `index.html?a=1&b=2` is written out
 * as `a=1&amp;b=2` -- and a query string read without undoing that gains a
 * parameter called `amp;b`. So it is decoded, pinned, and escaped again, and
 * a link that did not change keeps the exact bytes it arrived with.
 */
export function pinLinks(html, commit, { viewer = "" } = {}) {
  return String(html).replace(/href="([^"]*)"/g, (whole, href) => {
    const plain = decoded(href);
    const pinned = pinnedHref(plain, commit, { viewer });
    return pinned === plain ? whole : `href="${pinned.replace(/&/g, "&amp;")}"`;
  });
}
