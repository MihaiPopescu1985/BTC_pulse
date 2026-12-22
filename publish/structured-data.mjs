// What an article's page says to a machine: schema.org, as JSON-LD.
//
// The page already states all of this in prose and in its byline. This states
// it again in the vocabulary a search engine reads, for the same reason the
// catalogue page does: a reader that indexes rather than reads should not have
// to parse sentences to learn who wrote something and when.
//
// Only published articles carry it. A draft is not listed in the sitemap and
// is linked from nowhere, and structured data is a publication signal -- a
// draft that carried it would be announcing itself as the thing its own header
// says it is not.
//
// Nothing here is typed. Every value is read out of the article's own header,
// which is the file the prose above it is read from too.

import { SITE } from "./site.mjs";

/** The one licence the project's own words are under. */
export const LICENSE = "https://creativecommons.org/publicdomain/zero/1.0/";

/** The site an article is part of. */
export const WEBSITE = { "@type": "WebSite", name: "BTC Pulse", url: SITE };

/** Longer than this and a headline is a paragraph, and is cut by whatever
 * shows it. Worth failing on rather than publishing truncated. */
const HEADLINE_LIMIT = 110;

/**
 * One article's page, as schema.org describes a page.
 *
 * `reviewedBy` sits on the page and `author` sits on the article, because that
 * is where schema.org puts them: a page is what somebody checked, a work is
 * what somebody wrote.
 *
 * `author` is plain text, and that is a decision rather than an oversight.
 * `written:` is free text on purpose -- a model, a person, several, or just
 * "human" -- because a fixed vocabulary would have to be guessed at now and be
 * wrong later. schema.org's `author` expects a Person or an Organization, and
 * "Claude Opus 5" is neither; writing it as a Person would state in a machine-
 * readable form that a person of that name exists. The expected type is a soft
 * constraint and text is read as a name, so the disclosure survives and no
 * claim is made that the header does not make.
 *
 * There is no `dateModified`. A published article is frozen, so the only thing
 * that moves is the markup around it, and a date that said so would report the
 * last time somebody ran the generator -- which is the same reason the sitemap
 * states no `lastmod` from git.
 */
export function pageNode(meta, { url }) {
  if (meta.status !== "published") {
    throw new Error(`${meta.title}: only a published article is stated this way`);
  }
  if (meta.title.length > HEADLINE_LIMIT) {
    throw new Error(`"${meta.title}" is ${meta.title.length} characters, over ${HEADLINE_LIMIT}`);
  }
  const article = {
    "@type": "Article",
    headline: meta.title,
    description: meta.summary,
    datePublished: meta.date,
    license: LICENSE,
  };
  // Named only when the header names it. A draft cannot reach here, but an
  // article published without the line would otherwise be given an empty one.
  if (meta.written) article.author = meta.written;

  const node = {
    "@context": "https://schema.org/",
    "@type": "WebPage",
    "@id": url,
    url,
    isPartOf: WEBSITE,
    mainEntity: article,
  };
  if (meta.reviewed) {
    node.reviewedBy = { "@type": "Person", name: meta.reviewed };
  }
  return node;
}

/**
 * JSON that cannot end the script element it is written into.
 *
 * A `<` inside a title or a summary would be read by the HTML parser before
 * the JSON parser ever saw it, and `</script>` in a summary would end the
 * block early and spill the rest onto the page.
 */
export function safe(payload) {
  return payload
    .replace(/&/g, "\\u0026")
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e");
}

/** The block, written out at a page's own indentation. */
export function block(node, { indent = "  " } = {}) {
  const payload = safe(JSON.stringify(node, null, 2));
  const body = payload.split("\n").map((line) => `${indent}${line}`).join("\n");
  return `${indent}<script type="application/ld+json">\n${body}\n${indent}</script>\n`;
}
