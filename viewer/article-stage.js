// Presentation mode: the article as a fixed stage, stepped from the keyboard.
//
// This is a mode of the article page rather than a page of its own, because
// only an article's own page may read its results. The beats come from
// `article-beats.js` and the figures from `article-charts.js`, so what is
// shown here is the same claim drawn from the same spec as the page -- there
// is no second description of a figure that could disagree with the first.
//
// The stage is a fixed rectangle at video resolution, scaled to the window
// with a transform. Layout happens at full stage size and the whole thing is
// scaled afterwards, so a chart is drawn at 1920 wide however small the window
// is and the composition is identical on any machine. Nothing here reads the
// window except to compute that one number.
//
// Every control is hidden in clean mode, which is what makes a recording
// clean, and is why all of it has to work from the keyboard.

import { marked } from "./lib/marked.esm.js";

/**
 * The two shapes, at the resolution each is recorded at.
 *
 * They do not share a type scale. With one unit set to a hundredth of the
 * short side, a caption lands at 3.0% of frame height in 16:9 and 1.7% in
 * 9:16, against the ~4% a phone wants -- a 16:9 composition in a vertical
 * stage is not a vertical design. So the sizes are declared per aspect, in
 * `stage.css`, against frame height rather than against a shared unit.
 */
export const ASPECTS = Object.freeze({
  "16x9": Object.freeze({ width: 1920, height: 1080 }),
  "9x16": Object.freeze({ width: 1080, height: 1920 }),
});

export const ASPECT_NAMES = Object.keys(ASPECTS);

/** Which stage the URL asks for, or null when it asks for none. */
export function readAspect(search) {
  const asked = new URLSearchParams(String(search ?? "")).get("present");
  if (asked === null) return null;
  // `?present` and `?present=1` are the ordinary way in, and mean the shape
  // most things are recorded in.
  if (asked === "" || asked === "1") return "16x9";
  return ASPECT_NAMES.includes(asked) ? asked : null;
}

/**
 * How far the stage is scaled to sit inside the window: the smaller of the
 * two ratios, so the whole frame is visible and nothing is cropped.
 *
 * Above 1 on a large monitor, which is fine to look at. A recording wants the
 * window at least as large as the stage, or the capture is resampled.
 */
export function scaleFor(stage, view) {
  const width = Number(view?.width) || 0;
  const height = Number(view?.height) || 0;
  if (width <= 0 || height <= 0) return 1;
  return Math.min(width / stage.width, height / stage.height);
}

/** Where `index` lands in a run of `count` beats, kept inside it. */
export function clamp(index, count) {
  if (count <= 0) return 0;
  return Math.min(Math.max(index, 0), count - 1);
}

const KEYS = {
  ArrowRight: "next",
  ArrowDown: "next",
  PageDown: "next",
  " ": "next",
  Enter: "next",
  ArrowLeft: "previous",
  ArrowUp: "previous",
  PageUp: "previous",
  Backspace: "previous",
  Home: "first",
  End: "last",
  Escape: "leave",
  c: "clean",
  C: "clean",
  v: "turn",
  V: "turn",
};

/** Which move a key asks for, or null when the key is not ours. */
export function moveFor(key) {
  return Object.prototype.hasOwnProperty.call(KEYS, key) ? KEYS[key] : null;
}

const escape = (text) => String(text).replace(/[&<>"]/g, (one) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;",
}[one]));

/**
 * One beat, as the HTML of a frame. A figure's box is left empty and named,
 * for the caller to draw into once the frame is in the document -- the same
 * order the page itself uses, so a reader never sees a box become a chart.
 *
 * @returns {{html: string, plot: string|null}}
 */
export function frameFor(beat, { id = "stage-figure" } = {}) {
  const line = beat.line ? marked.parseInline(beat.line) : "";
  if (beat.kind === "title") {
    return {
      html: `<div class="frame frame-title">`
        + `<h1>${escape(beat.heading)}</h1>`
        + (line ? `<p class="lede">${line}</p>` : "")
        + `</div>`,
      plot: null,
    };
  }
  return {
    html: `<div class="frame frame-figure">`
      + `<h2>${escape(beat.heading)}</h2>`
      + (line ? `<p class="line">${line}</p>` : "")
      + `<div class="stage-plot" id="${escape(id)}"></div>`
      + `<p class="about" id="${escape(id)}-about"></p>`
      + `</div>`,
    plot: id,
  };
}

/**
 * Put the stage on the page and drive it.
 *
 * `drawFigure` is handed the beat's chart spec and the box to draw it in, and
 * returns what the figure says about itself; the stage knows nothing about
 * charts beyond that. `onLeave` puts the reader back in the article.
 *
 * @param {{beats: Array, aspect?: string, elements: object,
 *          drawFigure?: Function, onLeave?: Function, view?: object}} options
 */
export function mountStage({
  beats,
  aspect = "16x9",
  elements,
  drawFigure = null,
  onLeave = null,
  view = globalThis,
}) {
  const state = { at: 0, aspect, clean: false };
  let drawn = 0;

  const size = () => ASPECTS[state.aspect];

  function fit() {
    const stage = size();
    const scale = scaleFor(stage, { width: view.innerWidth, height: view.innerHeight });
    elements.stage.style.width = `${stage.width}px`;
    elements.stage.style.height = `${stage.height}px`;
    // A scaled box still occupies its unscaled size in the layout, so it is
    // taken out of the flow and centred on its own midpoint instead.
    elements.stage.style.transform = `translate(-50%, -50%) scale(${scale})`;
    elements.stage.dataset.aspect = state.aspect;
  }

  function show() {
    const beat = beats[state.at];
    if (!beat) return;
    drawn += 1;
    const { html, plot } = frameFor(beat, { id: `stage-figure-${drawn}` });
    elements.stage.innerHTML = html;
    fit();

    elements.stageCount.textContent = `${state.at + 1} / ${beats.length}`;
    elements.stageWrap.hidden = false;
    elements.stage.setAttribute("aria-label", `Beat ${state.at + 1} of ${beats.length}: ${beat.heading}`);

    if (plot && drawFigure) {
      const about = drawFigure(beat.chart, plot, size());
      const note = document.getElementById(`${plot}-about`);
      if (note) note.textContent = about ?? "";
    }
  }

  function go(move) {
    if (move === "next") state.at = clamp(state.at + 1, beats.length);
    else if (move === "previous") state.at = clamp(state.at - 1, beats.length);
    else if (move === "first") state.at = 0;
    else if (move === "last") state.at = clamp(beats.length - 1, beats.length);
    else if (move === "clean") state.clean = !state.clean;
    else if (move === "turn") {
      state.aspect = state.aspect === "16x9" ? "9x16" : "16x9";
    } else if (move === "leave") {
      elements.stageWrap.hidden = true;
      document.body.dataset.presenting = "";
      if (onLeave) onLeave();
      return;
    }
    elements.stageWrap.dataset.clean = state.clean ? "yes" : "";
    show();
  }

  function onKey(event) {
    const move = moveFor(event.key);
    if (move === null) return;
    if (event.preventDefault) event.preventDefault();
    go(move);
  }

  document.addEventListener("keydown", onKey);
  if (view.addEventListener) view.addEventListener("resize", fit);
  document.body.dataset.presenting = state.aspect;
  elements.stageWrap.dataset.clean = "";
  show();

  return { state, go, show, fit, onKey };
}
