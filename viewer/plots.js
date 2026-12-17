// What a chart in this viewer looks like, for every page that draws one.
//
// Nothing here touches the datasets or the page: a builder takes points and a
// window and returns a plain ECharts option. That is what lets the dashboard
// and an article draw the same chart without agreeing on anything but these
// functions -- and it is why an article cannot invent a chart that disagrees
// with the dashboard it links to.

import { bandPoints, bandsTooltip } from "./bands.js";

export const at = (date) => new Date(`${date}T00:00:00Z`).getTime();
export const grouped = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });

/** A number short enough for an axis label: 1.2k, 3.4M, 5.6B. */
export function compact(value) {
  if (value >= 1e9) return `${+(value / 1e9).toFixed(1)}B`;
  if (value >= 1e6) return `${+(value / 1e6).toFixed(1)}M`;
  if (value >= 1e3) return `${+(value / 1e3).toFixed(1)}k`;
  return String(+value.toFixed(2));
}

// ECharts cannot read a CSS variable, and light-dark() resolves only against a
// real element, so the tokens are read off a hidden probe at render time.
//
// Kept per document rather than per module: the probe belongs to the page it
// was appended to, and a test mounts more than one page into this module.
let probe = null;
let probeFor = null;

export function token(name) {
  if (probe === null || probeFor !== document) {
    probeFor = document;
    probe = document.createElement("span");
    probe.style.display = "none";
    document.body.appendChild(probe);
  }
  probe.style.color = `var(${name})`;
  return getComputedStyle(probe).color;
}

const channels = (colour) => (colour.match(/\d+(\.\d+)?/g) || []).slice(0, 3).map(Number);

/** `count` colours spread along the token ramp, for the stacked bands. */
export function ramp(count) {
  const lo = channels(token("--ramp-lo"));
  const hi = channels(token("--ramp-hi"));
  return Array.from({ length: count }, (unused, index) => {
    const t = count === 1 ? 0 : index / (count - 1);
    return `rgb(${lo.map((c, i) => Math.round(c + (hi[i] - c) * t)).join(",")})`;
  });
}

/**
 * What every chart here has in common bar its axes: no animation, the page's
 * typeface, and a tooltip in the panel colours.
 *
 * Apart from `common` because not every chart in this viewer plots a value
 * against a day, and the ones that do not still look like the ones that do.
 */
export function frame() {
  return {
    animation: false,
    textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
    tooltip: {
      trigger: "axis", axisPointer: { type: "line" },
      backgroundColor: token("--panel"), borderColor: token("--line"),
      textStyle: { color: token("--ink") },
    },
  };
}

export function common(view) {
  return {
    ...frame(),
    axisPointer: { link: [{ xAxisIndex: "all" }] },
    xAxis: {
      type: "time", min: view.from, max: view.to, splitLine: { show: false },
      axisLine: { lineStyle: { color: token("--line") } },
      axisLabel: { color: token("--muted"), fontSize: 12, hideOverlap: true },
    },
  };
}

// `zoom` is false where the chart is part of a text. A wheel over an inside
// zoom is a wheel the page does not scroll with, and a reader scrolling past a
// figure has not asked to change its period.
export function lineChart({ data, colour, format, view, scale, unit, zoom = true }) {
  return {
    ...common(view),
    tooltip: {
      ...common(view).tooltip,
      valueFormatter: (value) => unit(value),
    },
    grid: { left: 64, right: 16, top: 12, bottom: 28 },
    yAxis: {
      // A log axis cannot show a zero, so a linear one is offered for the days
      // a reader wants differences rather than ratios.
      type: scale === "linear" ? "value" : "log",
      axisLabel: { color: token("--muted"), fontSize: 12, formatter: format },
      splitLine: { lineStyle: { color: token("--line") } },
    },
    // 'filter' drops the points outside the window, which is what lets the log
    // axis rescale to the period on screen instead of staying squashed.
    dataZoom: zoom ? [{ type: "inside", xAxisIndex: 0, filterMode: "filter" }] : [],
    series: [{
      type: "line", data, symbol: "none",
      lineStyle: { width: 1.5, color: colour }, itemStyle: { color: colour },
    }],
  };
}

export function bandsChart({ labels, buckets, view, scale = "log", zoom = true }) {
  const colours = ramp(labels.length);
  const narrow = view.width < 640;
  const log = scale === "log";
  return {
    ...common(view),
    tooltip: {
      ...common(view).tooltip,
      // The points answer for themselves, so this survives a redraw at another
      // level of detail -- which only the series are rebuilt for.
      formatter: (params) => bandsTooltip(params, grouped.format),
    },
    grid: { left: narrow ? 56 : 72, right: 16, top: narrow ? 108 : 44, bottom: 28 },
    legend: {
      top: 0, type: "scroll", data: labels,
      textStyle: { color: token("--muted"), fontSize: 12 },
      inactiveColor: token("--line"),
    },
    yAxis: {
      type: log ? "log" : "value",
      min: log ? null : 0,
      axisLabel: { color: token("--muted"), fontSize: 12, formatter: (value) => compact(value) },
      splitLine: { lineStyle: { color: token("--line") } },
    },
    // 'none' because the bands are bucketed to the window already: holding
    // fewer points is what keeps this chart quick, not filtering it.
    dataZoom: zoom ? [{ type: "inside", xAxisIndex: 0, filterMode: "none" }] : [],
    // No sampling. LTTB picks different points per series, and eight bands
    // sampled separately no longer agree about which months exist.
    series: labels.map((label, index) => ({
      name: label, type: "line", symbol: "none",
      lineStyle: { width: 2, color: colours[index] }, itemStyle: { color: colours[index] },
      // Not connected across a gap: a band that saw nothing for a year did not
      // quietly carry on, and a line drawn through it would say it did.
      connectNulls: false,
      data: bandPoints(buckets, index, { blankZero: log }),
    })),
  };
}

/**
 * ECharts, once it is on the page. The dashboard loads it with a script tag
 * because every one of its charts is a chart; an article usually has none, and
 * a megabyte fetched for an article with no chart in it is a megabyte nobody
 * asked for.
 */
export function echartsReady(src = "lib/echarts.min.js") {
  if (globalThis.echarts) return Promise.resolve(globalThis.echarts);
  return new Promise((resolve, reject) => {
    const tag = document.createElement("script");
    tag.src = src;
    tag.addEventListener("load", () => resolve(globalThis.echarts));
    tag.addEventListener("error", () => reject(new Error(`${src} could not be loaded`)));
    document.body.appendChild(tag);
  });
}
