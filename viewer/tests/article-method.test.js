import { test } from "node:test";
import assert from "node:assert/strict";

import {
  MethodError, findBlocks, methodBlocks, needsSource, readMethodSpec, sliceFunction,
} from "../article-method.js";

const SOURCE = [
  "import numpy",
  "",
  "WINDOW = 30",
  "",
  "",
  "def shape(returns):",
  '    """What the distribution looks like."""',
  "    return {",
  "        'sd': returns.std(),",
  "    }",
  "",
  "",
  "def tails(returns):",
  "    counted = {}",
  "    for sigma in (3, 4, 5):",
  "        counted[sigma] = int((returns > sigma).sum())",
  "    return counted",
  "",
  "",
  "def last(rows):",
  "    return rows[-1]",
  "",
].join("\n");

const refuses = (run, pattern) => assert.throws(
  run,
  (error) => error instanceof MethodError && pattern.test(error.message),
  "accepted it",
);

const rendered = (json) => `<p>Before.</p>\n`
  + `<pre><code class="language-method">${json}\n</code></pre>\n<p>After.</p>\n`;

test("a function is cut out whole, at the lines it is on", () => {
  const cut = sliceFunction(SOURCE, "shape");
  assert.equal(cut.first, 6);
  assert.equal(cut.last, 10);
  assert.equal(cut.code, [
    "def shape(returns):",
    '    """What the distribution looks like."""',
    "    return {",
    "        'sd': returns.std(),",
    "    }",
  ].join("\n"));
});

// Python already says where a function ends: the next thing in the first
// column. Nothing here needs to parse anything to know that.
test("a function ends where the next thing in the first column starts", () => {
  assert.equal(sliceFunction(SOURCE, "tails").code.split("\n").length, 5);
  assert.match(sliceFunction(SOURCE, "tails").code, /return counted$/);
  // The last function in the file ends at the end of it.
  const cut = sliceFunction(SOURCE, "last");
  assert.equal(cut.code, "def last(rows):\n    return rows[-1]");
  assert.equal(cut.last, 21);
});

// A reader comparing a snippet against the repository should find the same
// bytes, so nothing is reflowed, re-indented or stripped.
test("the blank lines between two functions belong to neither", () => {
  assert.doesNotMatch(sliceFunction(SOURCE, "shape").code, /\n\s*$/);
  assert.doesNotMatch(sliceFunction(SOURCE, "tails").code, /\n\s*$/);
});

test("a function the analysis does not have is a failure that names it", () => {
  refuses(() => sliceFunction(SOURCE, "volatility", "analysis.py"),
    /analysis.py has no function called "volatility"/);
  // A name that only appears inside another function is not a function here.
  refuses(() => sliceFunction(SOURCE, "sum"), /no function called "sum"/);
});

test("a block names one function, and says so when it does not", () => {
  assert.deepEqual(readMethodSpec('{"method": "shape"}'), { method: "shape" });
  refuses(() => readMethodSpec('{"method": "shape()"}'), /is not the name of a function/);
  refuses(() => readMethodSpec("{}"), /is not the name of a function/);
  refuses(() => readMethodSpec('{"method": "shape", "lines": 5}', "method block 2"),
    /method block 2: "lines" is not something a method block says.*method/s);
  refuses(() => readMethodSpec("{method: shape}", "method block 1"),
    /method block 1 is not JSON/);
  refuses(() => readMethodSpec('["shape"]'), /not a set of keys and values/);
});

test("a fenced method block is found, and ordinary code is not", () => {
  const html = rendered("{&quot;method&quot;: &quot;shape&quot;}")
    + '<pre><code class="language-python">def shape(): pass</code></pre>';
  const found = findBlocks(html);
  assert.equal(found.length, 1);
  assert.equal(found[0].source.trim(), '{"method": "shape"}');
});

test("the block becomes the function, folded away until it is opened", () => {
  const html = methodBlocks(rendered("{&quot;method&quot;: &quot;tails&quot;}"), {
    source: SOURCE, file: "analysis.py",
  });
  assert.doesNotMatch(html, /language-method/);
  assert.match(html, /<details class="method"><summary>tails\(\), from analysis.py, lines 13 to 17<\/summary>/);
  assert.match(html, /<pre><code class="language-python">def tails\(returns\):/);
  // Shown as code, so what is in the file cannot become markup on the page.
  assert.match(html, /returns &gt; sigma/);
  assert.match(html, /<p>Before.<\/p>/);
});

test("one line is one line, not a range of one", () => {
  const html = methodBlocks(rendered("{&quot;method&quot;: &quot;only&quot;}"), {
    source: "def only(): return 1\n",
  });
  assert.match(html, /from analysis.py, line 1<\/summary>/);
});

// Said where the code was going, as a chart that cannot be drawn is. A fold
// that opens on nothing tells a reader less than a sentence does. The reason
// is escaped on the way in, because it is going into the page as text.
test("a block that cannot be shown says why, where it stands", () => {
  const missing = methodBlocks(rendered("{&quot;method&quot;: &quot;nope&quot;}"), { source: SOURCE });
  assert.match(missing,
    /This code could not be shown: analysis.py has no function called &quot;nope&quot;\./);

  const unread = methodBlocks(rendered("{&quot;method&quot;: &quot;shape&quot;}"), { source: null });
  assert.match(unread, /no analysis.py beside this article to take shape\(\) from/);

  const broken = methodBlocks(rendered("{&quot;method&quot;: 7}"), { source: SOURCE });
  assert.match(broken, /method block 1: &quot;7&quot; is not the name of a function/);
});

test("each block in the prose is numbered as it is read", () => {
  const two = rendered("{&quot;method&quot;: 1}") + rendered("{&quot;method&quot;: 2}");
  const html = methodBlocks(two, { source: SOURCE });
  assert.match(html, /method block 1:/);
  assert.match(html, /method block 2:/);
});

// The page has to have the file in hand before it renders anything.
test("an article that shows its analysis is told apart from one that does not", () => {
  assert.equal(needsSource('Text.\n\n```method\n{"method": "shape"}\n```\n'), true);
  assert.equal(needsSource("Text with `#numbers.a` and a chart.\n\n```chart\n{}\n```\n"), false);
  assert.equal(needsSource("```python\ndef shape(): pass\n```\n"), false);
});
