// The code an article shows, taken out of the analysis that produced it.
//
// An article explains a method in prose and a reader may want to see it. The
// code is not retyped into the text for that: the article writes a `method`
// block naming a function, and the page cuts that function out of the
// `analysis.py` committed beside the article -- the file that actually ran and
// wrote the results being cited a paragraph earlier.
//
// Retyping would let the two drift apart, and the drift would be invisible:
// prose showing code that no longer matches the analysis reads exactly like
// prose showing code that does. So nothing here formats, highlights or tidies
// what it finds. It reports the lines as they are in the file, and says which
// lines they were.

import { escaped } from "./articles.js";

const BLOCK = /<pre><code class="language-method">([\s\S]*?)<\/code><\/pre>/g;
const FENCE = /```method\n([\s\S]*?)```/g;
const NAME = /^[A-Za-z_]\w*$/;
const KEYS = ["method"];

export class MethodError extends Error {
  constructor(message) {
    super(message);
    this.name = "MethodError";
  }
}

/** Whether the Markdown asks to be shown any of its analysis. */
export function needsSource(markdown) {
  return [...String(markdown).matchAll(FENCE)].length > 0;
}

/** Every fenced `method` block in rendered HTML, with what it holds. */
export function findBlocks(html) {
  return [...String(html).matchAll(BLOCK)].map((found) => ({
    whole: found[0],
    // Rendered code is escaped, so it is read back as the author typed it
    // before anything parses it.
    source: found[1].replace(/&(?:amp|#39|quot|lt|gt);/g,
      (entity) => ({ "&amp;": "&", "&#39;": "'", "&quot;": '"', "&lt;": "<", "&gt;": ">" }[entity])),
  }));
}

/** One block's JSON, checked. */
export function readMethodSpec(source, where = "a method block") {
  let spec;
  try {
    spec = JSON.parse(source);
  } catch (thrown) {
    throw new MethodError(`${where} is not JSON: ${thrown.message}`);
  }
  if (spec === null || typeof spec !== "object" || Array.isArray(spec)) {
    throw new MethodError(`${where} is not a set of keys and values.`);
  }
  for (const key of Object.keys(spec)) {
    if (!KEYS.includes(key)) {
      throw new MethodError(`${where}: "${key}" is not something a method block says. `
        + `It may say ${KEYS.join(", ")}.`);
    }
  }
  if (typeof spec.method !== "string" || !NAME.test(spec.method)) {
    throw new MethodError(`${where}: "${spec.method}" is not the name of a function.`);
  }
  return { method: spec.method };
}

/**
 * One function, as it stands in a Python file.
 *
 * A function starts at its `def` in the first column and ends where the next
 * thing in the first column starts, which is what indentation already says in
 * Python. Nothing is reflowed: a reader comparing this against the file should
 * find the same bytes.
 *
 * @returns {{code: string, first: number, last: number}} 1-indexed lines
 */
export function sliceFunction(source, name, where = "the analysis") {
  const lines = String(source).split("\n");
  const opens = new RegExp(`^def\\s+${name}\\s*\\(`);
  const start = lines.findIndex((line) => opens.test(line));
  if (start < 0) {
    throw new MethodError(`${where} has no function called "${name}".`);
  }
  let end = start + 1;
  while (end < lines.length && (lines[end].trim() === "" || /^\s/.test(lines[end]))) {
    end += 1;
  }
  // A function is followed by the blank lines between it and the next one, and
  // those belong to neither.
  while (end > start + 1 && lines[end - 1].trim() === "") {
    end -= 1;
  }
  return { code: lines.slice(start, end).join("\n"), first: start + 1, last: end };
}

/**
 * Every method block in rendered HTML replaced by the function it names,
 * folded away until a reader opens it.
 *
 * Closed by default: the prose has already said what the function does, and a
 * reader who wants the code has said so by opening it.
 */
export function methodBlocks(html, { source = null, file = "analysis.py" } = {}) {
  let seen = 0;
  return String(html).replace(BLOCK, (whole) => {
    const [{ source: block }] = findBlocks(whole);
    seen += 1;
    const instead = (what) => `<p class="problem">This code could not be shown: ${escaped(what)}</p>`;
    let spec;
    try {
      spec = readMethodSpec(block, `method block ${seen}`);
    } catch (thrown) {
      return instead(thrown.message);
    }
    if (source === null) {
      return instead(`there is no ${file} beside this article to take ${spec.method}() from.`);
    }
    let cut;
    try {
      cut = sliceFunction(source, spec.method, file);
    } catch (thrown) {
      return instead(thrown.message);
    }
    const lines = cut.first === cut.last
      ? `line ${cut.first}`
      : `lines ${cut.first} to ${cut.last}`;
    return '<details class="method">'
      + `<summary>${escaped(`${spec.method}()`)}, `
      + `from ${escaped(file)}, ${lines}</summary>`
      + `<pre><code class="language-python">${escaped(cut.code)}</code></pre>`
      + "</details>";
  });
}
