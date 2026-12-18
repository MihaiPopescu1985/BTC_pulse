import { test } from "node:test";
import assert from "node:assert/strict";

import { mountArticle, sampleData, sourceOf } from "./helpers/page.js";
import { readFileSync } from "node:fs";

import { ASPECTS, clamp, frameFor, moveFor, readAspect, scaleFor } from "../article-stage.js";

const SHA = "1d757a8206342e15116049ee8c24834ed0a04729";
const DATA = sampleData({ first: "2024-01-01", days: 400 });

const RESULTS = JSON.stringify({
  meta: { dataset_commit: SHA, first_day: "2017-08-17", last_day: "2026-12-13", n: 3406 },
  numbers: { volatility_window_days: 30, excess_kurtosis: 15.751135493199005 },
  charts: {
    distribution: {
      edges: [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3],
      density: [0.1, 0, 4.2, 5.1, 0.8, 0.2],
      normal: [0.01, 0.4, 3.9, 4.0, 0.5, 0.02],
      student_t: [0.09, 0.5, 4.1, 5.0, 0.7, 0.18],
    },
    volatility_30d: [["2017-09-16", 1.1839], ["2017-09-17", 0.5]],
  },
});

const ARTICLE = `---
title: A worked example
date: 2026-12-15
status: published
summary: One sentence about it.
data: ${SHA}
---

The opening, which leads. A second sentence the title card does not want.

## Shape

Here is the distribution, with two curves over it.

\`\`\`chart
{"chart": "distribution"}
\`\`\`

## Volatility

The clustering is easier to see directly.

\`\`\`chart
{"chart": "volatility"}
\`\`\`

## The answers

The thresholds below were fixed in advance.
`;

const files = {
  "../articles/worked/article.md": ARTICLE,
  "../articles/worked/results.json": RESULTS,
};

const present = async (search = "?a=worked&present=16x9") => mountArticle({ search, files, data: DATA });

// --- what the URL asks for ---------------------------------------------------

test("the URL says which stage, and says nothing by default", () => {
  assert.equal(readAspect("?a=worked"), null);
  assert.equal(readAspect(""), null);
  assert.equal(readAspect("?a=worked&present"), "16x9");
  assert.equal(readAspect("?a=worked&present=1"), "16x9");
  assert.equal(readAspect("?a=worked&present=9x16"), "9x16");
});

test("a shape this page does not record is not a stage", () => {
  assert.equal(readAspect("?present=4x3"), null);
  assert.equal(readAspect("?present=1080p"), null);
});

// --- the scale ---------------------------------------------------------------

// The whole frame has to be visible, so the tighter of the two ratios wins.
test("the stage is scaled by whichever side runs out first", () => {
  assert.equal(scaleFor(ASPECTS["16x9"], { width: 1920, height: 1080 }), 1);
  assert.equal(scaleFor(ASPECTS["16x9"], { width: 960, height: 1080 }), 0.5);
  assert.equal(scaleFor(ASPECTS["16x9"], { width: 1920, height: 540 }), 0.5);
});

test("a vertical stage in a wide window is limited by the height", () => {
  assert.equal(scaleFor(ASPECTS["9x16"], { width: 1920, height: 960 }), 0.5);
});

test("a window of no size scales by one rather than by zero or NaN", () => {
  assert.equal(scaleFor(ASPECTS["16x9"], { width: 0, height: 0 }), 1);
  assert.equal(scaleFor(ASPECTS["16x9"], {}), 1);
});

test("a beat index is kept inside the run", () => {
  assert.equal(clamp(-3, 5), 0);
  assert.equal(clamp(9, 5), 4);
  assert.equal(clamp(0, 0), 0);
});

// --- the frames ---------------------------------------------------------------

test("a title frame carries the title and no figure", () => {
  const frame = frameFor({ kind: "title", heading: "A worked example", line: "The opening." });
  assert.equal(frame.plot, null);
  assert.match(frame.html, /<h1>A worked example<\/h1>/);
  assert.match(frame.html, /The opening\./);
});

test("a figure frame names a box for the chart and one for what it measures", () => {
  const frame = frameFor({ kind: "figure", heading: "Shape", line: "Here it is." }, { id: "f1" });
  assert.equal(frame.plot, "f1");
  assert.match(frame.html, /<div class="stage-plot" id="f1"><\/div>/);
  assert.match(frame.html, /<p class="about" id="f1-about"><\/p>/);
});

test("a heading is escaped, so an article cannot write markup into the stage", () => {
  const frame = frameFor({ kind: "title", heading: '<img src=x onerror="go()">', line: "" });
  assert.doesNotMatch(frame.html, /<img/);
  assert.match(frame.html, /&lt;img/);
});

// --- the keyboard -------------------------------------------------------------

test("the keys that move, and the keys that are not ours", () => {
  assert.equal(moveFor("ArrowRight"), "next");
  assert.equal(moveFor(" "), "next");
  assert.equal(moveFor("ArrowLeft"), "previous");
  assert.equal(moveFor("Home"), "first");
  assert.equal(moveFor("Escape"), "leave");
  assert.equal(moveFor("c"), "clean");
  assert.equal(moveFor("v"), "turn");
  assert.equal(moveFor("q"), null);
  assert.equal(moveFor("constructor"), null);
});

// --- on the page ----------------------------------------------------------------

test("the stage opens on the title beat, scaled to the window", async () => {
  const page = await present();
  assert.equal(page.failure, null);
  const stage = page.stage();
  assert.equal(stage.shown, true);
  assert.equal(stage.aspect, "16x9");
  assert.equal(stage.count, "1 / 3");
  assert.match(stage.html, /<h1>A worked example<\/h1>/);
  // 1280/1920 is the tighter ratio against 800/1080.
  assert.match(stage.transform, /scale\(0\.6666/);
});

// Only the sections that carry a figure, so "The answers" is not a beat.
test("the beats are the title and the figures, not every section", async () => {
  const page = await present();
  assert.equal(page.stage().count, "1 / 3");
  page.press("ArrowRight");
  assert.match(page.stage().html, /<h2>Shape<\/h2>/);
  page.press("ArrowRight");
  assert.match(page.stage().html, /<h2>Volatility<\/h2>/);
  assert.equal(page.stage().count, "3 / 3");
});

test("it does not run off either end", async () => {
  const page = await present();
  page.press("ArrowLeft");
  assert.equal(page.stage().count, "1 / 3");
  for (let index = 0; index < 6; index += 1) page.press("ArrowRight");
  assert.equal(page.stage().count, "3 / 3");
});

test("Home and End go to the first and last beat", async () => {
  const page = await present();
  page.press("End");
  assert.equal(page.stage().count, "3 / 3");
  page.press("Home");
  assert.equal(page.stage().count, "1 / 3");
});

test("a key that is not ours is left to the browser", async () => {
  const page = await present();
  assert.equal(page.press("ArrowRight"), true, "a key we handle is taken");
  assert.equal(page.press("q"), false, "a key we do not handle is not");
});

// A recording shows no controls, which is why every control is a key.
test("clean mode hides the readout, and turns back on", async () => {
  const page = await present();
  assert.equal(page.stage().clean, false);
  page.press("c");
  assert.equal(page.stage().clean, true);
  page.press("c");
  assert.equal(page.stage().clean, false);
});

// The same beats, composed for the other shape: a 16:9 composition in a
// vertical stage is not a vertical design, so the stage says which it is in
// and the type scale follows from that.
test("turning the stage changes the shape and keeps the beat", async () => {
  const page = await present();
  page.press("ArrowRight");
  assert.equal(page.stage().aspect, "16x9");
  page.press("v");
  const turned = page.stage();
  assert.equal(turned.aspect, "9x16");
  assert.equal(turned.count, "2 / 3");
  assert.match(turned.html, /<h2>Shape<\/h2>/);
  // 800/1920 is tighter than 1280/1080.
  assert.match(turned.transform, /scale\(0\.41666/);
});

test("leaving puts the reader back in the article without the mode", async () => {
  const page = await present();
  page.press("Escape");
  assert.equal(page.stage().shown, false);
  assert.equal(page.url(), "article.html?a=worked");
});

test("a figure beat draws its chart at stage width, from the article's own spec", async () => {
  const page = await present();
  page.press("ArrowRight");
  const figures = page.figures();
  assert.equal(figures.length, 3, "two in the prose, one on the stage");
  const staged = figures[figures.length - 1];
  assert.equal(staged.where, "stage-figure-2");
  assert.ok(staged.sets > 0, "the staged chart was given an option");
});

// What a figure measures has to be on the frame: the design rule is that every
// chart says what is summed, over what period, in which timezone and scale.
test("a figure frame says what the figure measures", async () => {
  const page = await present();
  page.press("End");
  // The frame is written as HTML, which this stub does not parse, so the box
  // the stage named is asked for the way the page asks for it.
  // The box is named for how many frames have been shown, not for which
  // beat: a frame always gets a box of its own.
  const about = page.elements["stage-figure-2-about"];
  assert.match(about.textContent, /Annualised volatility of daily log returns over a 30-day window/);
  assert.match(about.textContent, /\(UTC\)/);
});

// Each frame is new markup, so the chart in the one before it is holding a box
// that has left the document.
test("the chart of the frame being replaced is disposed, not abandoned", async () => {
  const page = await present();
  page.press("ArrowRight");
  const first = page.figures()[page.figures().length - 1];
  assert.equal(first.disposed, false);
  page.press("ArrowRight");
  assert.equal(first.disposed, true, "the previous staged chart is still held");
  assert.equal(page.figures()[page.figures().length - 1].disposed, false);
});

test("the stage says where a reader is, for a reader who cannot see it", async () => {
  const page = await present();
  assert.equal(page.stage().label, "Beat 1 of 3: A worked example");
});

// --- the bar, for a reader who cannot press anything -------------------------
//
// A frame covers the page, so until these existed a reader who reached the
// stage on a phone was in a room with no door: the keys were every control
// there was, and nothing on a touch screen presses one. Reloading was the way
// out, and nothing said so.

test("the bar moves through the beats, for a reader with no key to press", async () => {
  const page = await present();
  assert.equal(page.stage().count, "1 / 3");
  page.tap("stage-next");
  assert.equal(page.stage().count, "2 / 3");
  assert.match(page.stage().html, /<h2>Shape<\/h2>/, "the frame moved, not just the count");
  page.tap("stage-next");
  assert.equal(page.stage().count, "3 / 3");
  page.tap("stage-previous");
  assert.equal(page.stage().count, "2 / 3");
});

test("the bar leaves, and leaves what Escape leaves", async () => {
  const tapped = await present();
  tapped.tap("stage-leave");
  assert.equal(tapped.stage().shown, false);
  assert.equal(tapped.url(), "article.html?a=worked");

  const pressed = await present();
  pressed.press("Escape");
  assert.deepEqual(
    { shown: tapped.stage().shown, url: tapped.url() },
    { shown: pressed.stage().shown, url: pressed.url() },
  );
});

// The keys clamp and say nothing, which is all a key can do. A button can say
// it, and a tap that does nothing on a screen with no other control reads as a
// page that has stopped working.
test("an end of the run is said on the button that would not move", async () => {
  const page = await present();
  assert.deepEqual(page.stage().ends,
    { "stage-previous": true, "stage-next": false, "stage-leave": false });
  page.tap("stage-next");
  assert.deepEqual(page.stage().ends,
    { "stage-previous": false, "stage-next": false, "stage-leave": false });
  page.press("End");
  assert.deepEqual(page.stage().ends,
    { "stage-previous": false, "stage-next": true, "stage-leave": false });
  page.press("Home");
  assert.equal(page.stage().ends["stage-previous"], true);
});

/* Two things about the bar are written in article.html and in stage.css, where
 * nothing the page runs can be asked about them.
 *
 * It is outside the frame because the frame is scaled to the window: on a
 * phone a 16:9 stage comes out around a fifth of its declared size, so a 44px
 * button inside it would be a 9px one -- the design rule it breaks is the one
 * that exists for exactly this reader.
 *
 * And it offers only moving and leaving. Clean mode takes the whole bar away,
 * which is what makes a recording clean and is safe only while `c` is the one
 * way into it: a button for it would let a reader hide the exit they came to
 * the bar for and be trapped again, by the fix. */
test("the bar is outside the scaled frame, and offers no way to hide itself", () => {
  const html = sourceOf("article.html");
  const wrap = html.slice(html.indexOf('<div class="stage-wrap"'));
  assert.match(wrap, /<div class="stage" id="stage"[^>]*><\/div>/,
    "the frame is empty in the markup, so nothing of the page's is inside it");
  assert.ok(wrap.indexOf('id="stage-chrome"') > wrap.indexOf('id="stage"'),
    "the bar is a sibling of the frame, not a child of it");

  const buttons = [...wrap.matchAll(/<button id="stage-([a-z]+)"[^>]*>([^<]+)<\/button>/g)]
    .map(([, id, text]) => [id, text]);
  assert.deepEqual(buttons, [["previous", "Back"], ["next", "Next"], ["leave", "Leave"]]);

  const css = readFileSync(new URL("../stage.css", import.meta.url), "utf8");
  assert.match(css, /\.stage-wrap\[data-clean="yes"\] \.stage-chrome \{\s*display: none;/,
    "a recording shows no bar");
  assert.match(css, /\.stage-controls button \{[^}]*min-height: 44px;/,
    "the one reader who needs the bar is the one the 44px rule is for");
});

/* Leaving hid the frame and corrected the URL, and left the page in a state
 * that was neither presenting nor not. The page is built once, from the URL it
 * was opened with, and the way into the stage was built only for a reader who
 * had not presented yet -- so a reader who presented and came back had lost
 * it, and reloading was the only way in. That is the remedy the frame itself
 * had until the bar, and the same answer: the article says what you can do.
 *
 * The other half is that the stage came back on its own. Every move but
 * leaving ends in show(), which puts the frame on the page again, so one arrow
 * key undid the leaving -- an arrow key being what a tablet with a keyboard
 * case sends when its reader means to scroll the article they just returned
 * to. */

test("leaving puts the way back into the presentation where it can be found", async () => {
  const page = await present();
  page.tap("stage-leave");
  assert.deepEqual(page.links("present-link"), ["article.html?a=worked&present=16x9"]);
  assert.match(page.text("present-link"), /Present this article \(3 beats\)/);
});

test("a stage the reader has left stays left, and gives the keys back", async () => {
  const page = await present();
  page.press("Escape");
  assert.equal(page.press("ArrowRight"), false, "the article's keys are its own again");
  assert.equal(page.stage().shown, false, "and the frame did not come back with them");
  page.press("Home");
  page.press("c");
  assert.equal(page.stage().shown, false);
  // Nor does the bar, which a browser hides with the wrap but a test can reach.
  page.tap("stage-next");
  assert.equal(page.stage().shown, false);
});

// --- when it was not asked for -----------------------------------------------

test("without the mode there is no stage, and the keys do nothing", async () => {
  const page = await mountArticle({ search: "?a=worked", files, data: DATA });
  assert.equal(page.failure, null);
  assert.equal(page.stage().shown, false);
  assert.equal(page.press("ArrowRight"), false);
  assert.equal(page.stage().shown, false);
});

// The frame shows no controls, so the way in cannot be one of them.
test("an article with figures offers a way into the stage from the page", async () => {
  const page = await mountArticle({ search: "?a=worked", files, data: DATA });
  assert.deepEqual(page.links("present-link"), ["article.html?a=worked&present=16x9"]);
  assert.match(page.text("present-link"), /3 beats/);
});
