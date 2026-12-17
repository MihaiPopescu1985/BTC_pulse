// One article, built in the browser from a Markdown file.
//
// A figure in an article comes from one of two places, and the page keeps them
// apart because they are different claims. A figure the article *cites* --
// `#numbers.excess_kurtosis` -- was measured once, offline, and is read out of
// the `results.json` committed beside the text; it cannot go stale, because
// nothing about it moves again. A figure the article *computes* --
// `=close(2017-08-17)` -- is read out of the datasets as they stand while the
// page is open; it cannot go stale either, but the sentence around it can, so
// the article states what it is leaning on and a test watches those statements.
//
// What the article pins either way is its *links*: they carry the commit it
// was written against, so a reader can see the charts the author saw.

import { chartBlocks, figureFor, needsDatasets, needsResults } from "./article-charts.js";
import { facts, findCitations as findLiveCitations, render } from "./article-numbers.js";
import { methodBlocks, needsSource } from "./article-method.js";
import { findCitations, readResults, render as renderResults } from "./article-results.js";
import { isSlug, parseArticle, pinLinks } from "./articles.js";
import { fetchJson, fetchText, loadPublished } from "./data.js";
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
const whole = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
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

  // The datasets are nearly two megabytes, and an article that answered its
  // question offline reads none of them: its figures were measured once and
  // its charts are drawn from those. So they are fetched by an article that
  // computes a figure while the page is open, or draws a chart of the data as
  // it stands, and by no other.
  const live = findLiveCitations(body).length > 0;
  const published = live || needsDatasets(body) ? await loadPublished() : null;

  // An article that answered its question offline cites its own results or
  // draws them, and they are fetched only by an article that does one of the
  // two -- the way ECharts is fetched only by one with a chart in it. A draft
  // that has not run its analysis yet asks for nothing.
  const results = findCitations(body).length === 0 && !needsResults(body)
    ? null
    : readResults(
      await fetchJson(`../articles/${slug}/results.json`),
      `${slug}/results.json`,
    );

  // The analysis itself, for an article that shows any of it. Fetched for the
  // same reason and on the same terms as the results: most articles ask for
  // none of this, and a file nobody asked for is a file nobody should wait on.
  const analysis = needsSource(body)
    ? await fetchText(`../articles/${slug}/analysis.py`)
    : null;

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
  // The frozen figures are put in first, then the computed ones. The two
  // cannot be confused for each other -- `#key` reads a result, `=call()`
  // reads the datasets -- and an article is free to do both.
  const cited = results === null ? body : renderResults(body, results);
  const computed = published === null
    ? cited
    : render(cited, facts({ price: published.price, txSize: published.bands }));
  const written = pinLinks(marked.parse(computed), meta.data);
  // The charts are built before anything is written, so the page is assigned
  // once and a reader never sees a block of JSON turn into a figure.
  const drawn = chartBlocks(written, {
    published, results, commit: meta.data, width: prose.clientWidth || 640,
  });
  // innerHTML, which is safe only while every article comes from this
  // repository. The day an article arrives from anywhere else, this line is
  // the one to change.
  prose.innerHTML = methodBlocks(drawn.html, { source: analysis });

  if (drawn.figures.length > 0) {
    // Fetched here rather than in the page's head: most articles have no chart
    // in them, and a megabyte is a poor way to begin one that does not.
    const echarts = await echartsReady();
    const live = drawn.figures.map((figure) => ({
      spec: figure.spec,
      chart: echarts.init(document.getElementById(figure.id)),
    }));
    for (const { chart, spec } of live) {
      chart.setOption(
        figureFor(spec, { published, results }, { width: prose.clientWidth || 640 }).option,
      );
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
          chart.setOption(figureFor(spec, { published, results }, { width }).option, true);
          chart.resize();
        }
      }, 100);
    };
    themeChanged = rebuild;
    new ResizeObserver(rebuild).observe(prose);
  }

  // Two provenances, and an article may lean on either. A figure it cites was
  // measured once, offline, against the data named here; a figure it computes
  // is read out of the datasets as they stand while the page is open.
  say("footnote", [
    results === null ? null
      : `The figures this article cites were computed offline from the datasets as `
        + `they stood at commit ${results.meta.dataset_commit.slice(0, 7)}, over `
        + `${whole.format(results.meta.n)} days ending ${results.meta.last_day}.`,
    // Named only where it is true. An article that reads nothing live should
    // not tell a reader that its figures come from data that is still moving.
    published === null ? null
      : `Charts and any figure computed here read the published datasets, which end on `
        + `${published.coverage.through}. Served by ${published.source.host}.`,
  ].filter((part) => part !== null).join(" "));
}
