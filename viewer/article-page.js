// One article, built in the browser from a Markdown file and the datasets.
//
// The figures are computed from the data as it stands now, not from the data
// the article was written against. That is the trade 1.6 named: a computed
// number cannot go stale, and the sentence around it can, so the article says
// what it is leaning on and a test watches those statements. What the article
// pins is its *links*: they carry the commit it was written against, so a
// reader can see the charts the author saw.

import { chartBlocks, figureFor } from "./article-charts.js";
import { facts, render } from "./article-numbers.js";
import { isSlug, parseArticle, pinLinks } from "./articles.js";
import { fetchText, loadPublished } from "./data.js";
import { echartsReady } from "./plots.js";
import { installTheme } from "./theme.js";
import { marked } from "./lib/marked.esm.js";

// The charts hold colours that were resolved when they were drawn, so a page
// with figures on it has something to do when the theme changes. It is set
// once there are figures; the switch itself works from the first moment,
// including on an article that failed to load.
let themeChanged = () => {};
installTheme(document.getElementById("theme"), () => themeChanged());

const say = (id, text) => { document.getElementById(id).textContent = text; };
const longDay = (date) => new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

function stop(what) {
  const note = document.getElementById("problem");
  note.hidden = false;
  note.textContent = what;
  say("title", "Not found");
  document.title = "Not found — BTC Pulse";
}

const slug = new URLSearchParams(location.search).get("a");
if (!isSlug(slug)) {
  // The slug becomes a path, so it is checked before it is one, not after.
  stop(slug === null
    ? "This link does not say which article to show."
    : `"${slug}" is not an article.`);
} else {
  // `articles/` is a layer of its own, beside `datasets/`, so the path out of
  // the viewer is the same shape as the one `data.js` uses for a dataset.
  const source = await fetchText(`../articles/${slug}/article.md`);
  const { meta, body } = parseArticle(source, `${slug}/article.md`);
  const published = await loadPublished();

  document.title = `${meta.title} — BTC Pulse`;
  say("title", meta.title);

  const byline = document.getElementById("byline");
  // A draft is not listed, but its URL still works and gets shared. Saying so
  // here is the difference between an unfinished article and a wrong one.
  if (meta.status === "draft") {
    const draft = document.createElement("strong");
    draft.textContent = "Draft.";
    byline.append(draft, " ");
  }
  if (meta.data) {
    byline.append(`${longDay(meta.date)}. Written against the data as it stood at commit `);
    const code = document.createElement("code");
    code.textContent = meta.data.slice(0, 7);
    byline.append(code, ". ");
    const asThen = document.createElement("a");
    asThen.href = `index.html?data=${meta.data}`;
    asThen.textContent = "See the charts as they were";
    byline.append(asThen, ".");
  } else {
    // No commit to name, so no link to the charts as they were. Offering one
    // anyway would point at today's data and say it was what the author saw.
    byline.append(`${longDay(meta.date)}. Pinned to no dataset commit: `
      + "nothing here has been computed from data this article named.");
  }

  // 1.7: nothing is fetched from Google until the reader asks for the video.
  // A still frame would be better than this placeholder and needs a file in
  // the repository; the rule it is keeping is the same either way.
  if (meta.video) {
    const holder = document.getElementById("video");
    holder.hidden = false;
    const frame = document.createElement("div");
    frame.className = "frame";
    const what = document.createElement("p");
    what.className = "what";
    what.textContent = "This article as a video. Nothing is requested from "
      + "YouTube until you press play.";
    const play = document.createElement("button");
    play.type = "button";
    play.textContent = "Play the video";
    play.addEventListener("click", () => {
      const player = document.createElement("iframe");
      player.src = `https://www.youtube-nocookie.com/embed/${meta.video}?autoplay=1`;
      player.title = meta.title;
      player.allow = "accelerometer; autoplay; encrypted-media; picture-in-picture";
      player.allowFullscreen = true;
      frame.replaceWith(player);
    });
    frame.append(what, play);
    holder.append(frame);
  }

  const prose = document.getElementById("prose");
  const written = pinLinks(
    marked.parse(render(body, facts({ price: published.price, txSize: published.bands }))),
    meta.data,
  );
  // The charts are built before anything is written, so the page is assigned
  // once and a reader never sees a block of JSON turn into a figure.
  const drawn = chartBlocks(written, {
    published, commit: meta.data, width: prose.clientWidth || 640,
  });
  // innerHTML, which is safe only while every article comes from this
  // repository. The day an article arrives from anywhere else, this line is
  // the one to change.
  prose.innerHTML = drawn.html;

  if (drawn.figures.length > 0) {
    // Fetched here rather than in the page's head: most articles have no chart
    // in them, and a megabyte is a poor way to begin one that does not.
    const echarts = await echartsReady();
    const live = drawn.figures.map((figure) => ({
      spec: figure.spec,
      chart: echarts.init(document.getElementById(figure.id)),
    }));
    for (const { chart, spec } of live) {
      chart.setOption(figureFor(spec, published, { width: prose.clientWidth || 640 }).option);
    }

    // There is no zoom to lose here, so a figure that has to change is simply
    // built again at the width it now has. That is what makes the legend fit
    // after the column narrows, which resize() alone would not.
    let pending = 0;
    const rebuild = () => {
      clearTimeout(pending);
      pending = setTimeout(() => {
        const width = prose.clientWidth || 640;
        for (const { chart, spec } of live) {
          chart.setOption(figureFor(spec, published, { width }).option, true);
          chart.resize();
        }
      }, 100);
    };
    themeChanged = rebuild;
    new ResizeObserver(rebuild).observe(prose);
  }

  say("footnote",
    `Figures computed from the published datasets, which end on `
    + `${published.coverage.through}. Served by ${published.source.host}.`);
}
