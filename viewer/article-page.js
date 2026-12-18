// One article, built in the browser from a Markdown file.
//
// Every figure in an article was measured once, offline, and is read out of
// the `results.json` committed beside the text -- `#numbers.excess_kurtosis`.
// It cannot go stale, because nothing about it moves again. The page computes
// no figure of its own: what it can still draw from the datasets as they stand
// is a *chart*, and the footer says so where that is true, because "measured
// at this commit" and "drawn from the data as it is now" are different claims.
//
// What the article pins either way is its *links*: they carry the commit it
// was written against, so a reader can see the charts the author saw.

import { deriveBeats } from "./article-beats.js";
import { chartBlocks, figureFor, needsDatasets, needsResults, readChartSpec } from "./article-charts.js";
import { methodBlocks, needsSource } from "./article-method.js";
import { ASPECTS, mountStage, readAspect } from "./article-stage.js";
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
  // draws a chart of the data as it stands, and by no other.
  const published = needsDatasets(body) ? await loadPublished() : null;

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
  // The still is served from this repository rather than from i.ytimg.com,
  // because a thumbnail fetched from Google is Google being contacted on load,
  // which is the thing the facade exists to avoid.
  if (meta.video) {
    const holder = document.getElementById("video");
    holder.hidden = false;
    const frame = document.createElement("div");
    frame.className = "frame";
    if (meta.poster) {
      const still = document.createElement("img");
      still.className = "poster";
      still.src = `../articles/${slug}/${meta.poster}`;
      // The frame beside it says what this is, so the image is decoration of
      // that sentence rather than information a reader would otherwise miss.
      still.alt = "";
      still.loading = "lazy";
      frame.append(still);
    }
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
  const cited = results === null ? body : renderResults(body, results);
  const written = pinLinks(marked.parse(cited), meta.data);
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

  // Presentation mode is a mode of this page, not a page of its own: only an
  // article's own page may read its results, and a stage drawing its figures
  // is reading them. The beats are derived from the article that was just
  // rendered, so what is presented is the article as it stands.
  const beats = deriveBeats(source, meta);

  // Not a control of the stage -- the way into it, which has to live on the
  // article because the frame shows no controls. It is written whether or not
  // the stage is up, because the page is built once and a reader who leaves
  // the stage lands back on the page as it was built: offered only to someone
  // who has not presented yet, the way in is gone for everyone who has.
  if (beats.length > 1) {
    say("present-link", "");
    const link = document.getElementById("present-link");
    link.hidden = false;
    const anchor = document.createElement("a");
    anchor.href = `article.html?${new URLSearchParams({ a: slug, present: "16x9" })}`;
    anchor.textContent = `Present this article (${beats.length} beats)`;
    link.append(anchor);
  }

  const aspect = readAspect(location.search);
  if (aspect !== null && beats.length > 0) {
    const echarts = await echartsReady();
    let staged = null;
    mountStage({
      beats,
      aspect,
      elements: {
        stage: document.getElementById("stage"),
        stageWrap: document.getElementById("stage-wrap"),
        stageCount: document.getElementById("stage-count"),
        stagePrevious: document.getElementById("stage-previous"),
        stageNext: document.getElementById("stage-next"),
        stageLeave: document.getElementById("stage-leave"),
      },
      // The stage knows nothing about charts: it hands over the spec the
      // article wrote and the box it made, and is told what the figure says
      // about itself.
      drawFigure: (spec, where, stage) => {
        const box = document.getElementById(where);
        if (!box) return "";
        const figure = figureFor(
          readChartSpec(spec, `a presented chart of ${slug}`),
          { published, results },
          { width: stage.width },
        );
        // Each frame is new markup, so the chart in the frame it replaced is
        // holding a box that is no longer in the document. Stepping back and
        // forth through a presentation would collect one of those per move.
        if (staged) staged.dispose();
        staged = echarts.init(box);
        staged.setOption(figure.option);
        return figure.about ?? "";
      },
      onLeave: () => {
        // Back to the article at the same URL it was reached from, minus the
        // mode, so a reload does not drop the reader onto the stage again.
        const search = new URLSearchParams(location.search);
        search.delete("present");
        history.replaceState(null, "", `article.html?${search.toString()}`);
      },
    });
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
