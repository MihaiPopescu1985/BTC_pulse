// An article, as a sequence of frames to be shown one at a time.
//
// A presentation is not the article shrunk to fit a screen -- at a readable
// size a slide holds a heading, a figure and about a sentence, which is a
// fraction of any section. So the beats are *derived* from the article rather
// than written beside it: the article stays the single source, and an article
// published months ago becomes presentable without being touched, which is
// what the freezing rule requires of anything built on top of one.
//
// The rule is read off the shape an article already has. A section that
// carries a figure is making a point with it, and the paragraph immediately
// before that figure is the sentence written to introduce it. A section
// carrying no figure is apparatus -- the pre-registered thresholds, how to
// check the numbers -- and those sections also turn out to be the ones whose
// prose points at the page it is on ("the thresholds below", "every figure
// above"), which is a sentence that cannot be shown away from the page. So
// requiring a figure selects the narrative and drops the apparatus in one
// test, with nothing to configure.

const FRONT = /^---\r?\n[\s\S]*?\r?\n---\r?\n?/;
const FENCE = /^(```|~~~)[\s\S]*?^\1[^\n]*$/gm;
const HEADING = /^##\s+(.+)$/gm;
// A sentence ends at a stop followed by a space, and the colon that introduces
// a figure in prose is not wanted once the prose is the caption of one.
const SENTENCE = /^[\s\S]*?[.?!](?=\s|$)|^[\s\S]+/;

/** The header off the front, so the prose can be read on its own. */
export function withoutHeader(markdown) {
  return String(markdown).replace(FRONT, "");
}

/**
 * The `##` sections, in order, each with the prose under it. What comes before
 * the first heading is the article's opening and is returned as `lede`.
 */
export function sections(markdown) {
  const prose = withoutHeader(markdown);
  const heads = [...prose.matchAll(HEADING)];
  const lede = prose.slice(0, heads.length > 0 ? heads[0].index : prose.length);
  return {
    lede,
    sections: heads.map((found, index) => ({
      heading: found[1].trim(),
      body: prose.slice(
        found.index + found[0].length,
        index + 1 < heads.length ? heads[index + 1].index : prose.length,
      ),
    })),
  };
}

/**
 * The first sentence of the last paragraph of some prose, which is the line
 * that was written to introduce whatever came next.
 */
export function leadSentence(prose) {
  const text = String(prose).replace(FENCE, "");
  const paragraphs = text.split(/\r?\n\s*\r?\n/).map((one) => one.trim()).filter(Boolean);
  if (paragraphs.length === 0) return "";
  const last = paragraphs[paragraphs.length - 1].replace(/\s+/g, " ");
  return (last.match(SENTENCE)?.[0] ?? last).trim().replace(/:$/, "");
}

/**
 * The beats of an article: a title frame, then one frame for every figure,
 * in the order the article draws them.
 *
 * A figure's beat carries the chart block as the article wrote it, so the
 * presentation draws the same figure the page does, from the same spec,
 * rather than a second description of it that could disagree.
 *
 * @returns {Array<{kind: string, heading: string, line: string, chart?: string}>}
 */
export function deriveBeats(markdown, meta = {}) {
  const { lede, sections: found } = sections(markdown);
  const beats = [{
    kind: "title",
    heading: String(meta.title ?? "").trim(),
    line: leadFirst(lede),
  }];

  for (const section of found) {
    for (const chart of chartBlocks(section.body)) {
      beats.push({
        kind: "figure",
        heading: section.heading,
        // The prose up to this figure, so a section drawing two figures
        // introduces each with the sentence written above it rather than
        // repeating the one above the first.
        line: leadSentence(section.body.slice(0, chart.index)),
        chart: chart.spec,
      });
    }
  }
  return beats;
}

/**
 * Every `chart` block in some prose, with where it starts.
 *
 * Fences are walked in order rather than matched by pattern, because an
 * article may *show* a chart block as an example -- wrapped in a longer fence,
 * the way this project's own explainer shows a citation. A shown block is
 * prose about a figure, not a figure, and it is no more a beat than it is a
 * chart on the page.
 *
 * @returns {Array<{index: number, spec: string}>}
 */
export function chartBlocks(prose) {
  const lines = String(prose).split("\n");
  const found = [];
  let open = null;
  let at = 0;
  let start = 0;
  let body = [];

  for (const line of lines) {
    const fence = line.match(/^\s{0,3}(`{3,}|~{3,})\s*([^\s`]*)/);
    if (open === null) {
      if (fence) {
        open = { marker: fence[1], info: fence[2].toLowerCase() };
        start = at;
        body = [];
      }
    } else if (
      fence
      && fence[1][0] === open.marker[0]
      && fence[1].length >= open.marker.length
      && fence[2] === ""
    ) {
      if (open.info === "chart") found.push({ index: start, spec: `${body.join("\n")}\n` });
      open = null;
    } else {
      body.push(line);
    }
    at += line.length + 1;
  }
  return found;
}

/** The opening's *first* sentence: a lede leads, where a caption introduces. */
function leadFirst(prose) {
  const text = String(prose).replace(FENCE, "");
  const first = text.split(/\r?\n\s*\r?\n/).map((one) => one.trim()).filter(Boolean)[0];
  if (!first) return "";
  const line = first.replace(/\s+/g, " ");
  return (line.match(SENTENCE)?.[0] ?? line).trim().replace(/:$/, "");
}
