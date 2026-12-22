// What a browser adds to an article that has already been written.
//
// The page this runs on states its whole claim in markup: the prose, every
// figure's caption, the provenance under it. Nothing here may add a fact to
// that. What it adds is the drawing -- a chart in the box the caption belongs
// to -- and the controls a reader can press, which markup cannot carry.
//
// So this module assembles nothing. If it fails to load, or a reader runs no
// scripts at all, the article is still the article.

import {
  RESULT_CHARTS, datasetFigure, figureFor, readChartSpec,
} from "./article-charts.js";
import { readResults } from "./article-results.js";
import { fetchJson } from "./data.js";
import { echartsReady } from "./plots.js";
import { installTheme } from "./theme.js";

/** A figure holds colours resolved when it was drawn, so it is drawn again
 * when the tokens move. The switch itself works from the first moment. */
let themeChanged = () => {};
installTheme(document.getElementById("theme"), () => themeChanged());

/** JSON the page was written with, as the page carries it. */
function embedded(id) {
  const holder = document.getElementById(id);
  return holder === null ? null : JSON.parse(holder.textContent);
}

const written = embedded("figures") ?? [];
// A figure draws from what the page carries beside it, or from the results
// beside the page. One with neither would throw and leave the whole article
// undrawn -- every other figure with it -- so it is left alone instead, and
// keeps the caption that was carrying its claim all along.
const figures = written
  .filter((figure) => figure.series !== undefined
    || RESULT_CHARTS.includes(figure.spec?.chart))
  .map((figure) => ({
    id: figure.id,
    series: figure.series ?? null,
    // Checked rather than trusted, the same as in the browser's own path. This
    // page came out of this repository, and so did every article, and the
    // check still costs nothing and says which figure was wrong when one is.
    spec: readChartSpec(JSON.stringify(figure.spec), `figure ${figure.id}`),
  }));

if (figures.length > 0) {
  // Beside the page, because the page is in the article's folder: an article's
  // own results, read by that article's own page and by nothing else.
  // Fetched only by a page with a figure that needs them, the way the datasets
  // were: a file nobody asked for is a file nobody should wait on.
  const results = figures.some((figure) => figure.series === null)
    ? readResults(await fetchJson(new URL("results.json", location.href).href), "results.json")
    : null;

  const column = document.getElementById("prose");
  const widthNow = () => column?.clientWidth || 640;
  const echarts = await echartsReady();

  const live = [];
  for (const figure of figures) {
    const box = document.getElementById(figure.id);
    // A figure the page does not hold is not an error worth stopping for: the
    // rest of the article draws, and the caption of this one is still there.
    if (box === null) continue;
    live.push({ ...figure, chart: echarts.init(box) });
  }

  const draw = (width) => {
    for (const { chart, spec, series } of live) {
      const figure = series === null
        ? figureFor(spec, { results }, { width })
        : datasetFigure(spec, series, { width });
      chart.setOption(figure.option, true);
      chart.resize();
    }
  };
  draw(widthNow());

  // There is no zoom to lose, so a figure that has to change is built again at
  // the width it now has -- which is what makes a legend fit after the column
  // narrows, and what resize() alone would not do.
  let pending = 0;
  const rebuild = () => {
    clearTimeout(pending);
    pending = setTimeout(() => draw(widthNow()), 100);
  };
  themeChanged = rebuild;
  if (column) new ResizeObserver(rebuild).observe(column);
}
