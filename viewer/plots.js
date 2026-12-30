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
  // Shortened by magnitude and then given its sign back. The dashboard draws
  // prices and counts and never asked; the explorer draws returns and
  // z-scores, and a negative that skipped the shortening printed in full
  // beside its shortened neighbours.
  const size = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (size >= 1e9) return `${sign}${+(size / 1e9).toFixed(1)}B`;
  if (size >= 1e6) return `${sign}${+(size / 1e6).toFixed(1)}M`;
  if (size >= 1e3) return `${sign}${+(size / 1e3).toFixed(1)}k`;
  // Two decimals would print 0.0012 as 0, which a log axis does not have.
  if (size > 0 && size < 0.1) return String(+value.toPrecision(2));
  return String(+value.toFixed(2));
}

/**
 * A number as a reader would check it, for a tooltip rather than an axis.
 *
 * `compact` exists because an axis label is a wall of digits otherwise. A
 * tooltip is the opposite problem: it appears because somebody is reading one
 * value off one day, and 41.5k is not that value. Eight significant digits
 * holds a price to the cent and a log return to where it stops mattering,
 * across series that run from 0.0001 to millions.
 */
const PRECISE = new Intl.NumberFormat("en-GB", { maximumSignificantDigits: 8 });

export function precise(value) {
  return PRECISE.format(value);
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
export function ramp(count, floor = 0) {
  const lo = channels(token("--ramp-lo"));
  const hi = channels(token("--ramp-hi"));
  const mix = (t) => `rgb(${lo.map((c, i) => Math.round(c + (hi[i] - c) * t)).join(",")})`;
  return Array.from({ length: count }, (unused, index) => {
    const t = count === 1 ? 0 : index / (count - 1);
    // `floor` keeps the first step off the light end, whatever the count. The
    // bands take the whole ramp, their lightest being a band that is nearly
    // always the smallest; lines drawn over a white panel cannot, because the
    // light end of this ramp is the colour the day in progress is shaded in.
    return mix(floor + t * (1 - floor));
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
/**
 * The shading behind a day that is not over, or nothing when every day drawn
 * has finished.
 *
 * A band rather than a mark on the point, because the three charts draw three
 * different things -- a candle, a line, eight lines -- and one answer that
 * reads the same on all of them is one thing for a reader to learn. The candle
 * carries a dashed border as well, because it is the chart a reader checks the
 * price on and it costs one option to say it twice.
 *
 * `day` is the midnight the point is drawn at, and every daily point is drawn
 * centred on its midnight -- a candle's box, a line's vertex. So the column a
 * day occupies runs from half a day before that to half a day after, and the
 * band is that column rather than the span from one midnight to the next,
 * which would leave half the mark it is there to cover outside it.
 */
export function inProgress(day) {
  if (day === null || day === undefined) return undefined;
  const DAY_MS = 24 * 60 * 60 * 1000;
  const half = DAY_MS / 2;
  return {
    silent: true,
    // The structural grey is a two per cent difference against the panel, and
    // a band nobody can see is a band that says nothing. This is the palette's
    // lightest data colour, held back so it reads as ground and not as a mark.
    itemStyle: { color: token("--ramp-lo"), opacity: 0.45 },
    label: { show: false },
    data: [[{ xAxis: day - half }, { xAxis: day + half }]],
  };
}

/**
 * The wheel scrolls the page; a held key zooms the chart.
 *
 * ECharts' `inside` zoom takes the wheel as it comes, and it calls
 * preventDefault when it does, so on a page of stacked charts a reader
 * scrolling toward the next panel changes the period of the one under the
 * pointer instead and the page does not move. Nothing says that is what
 * happened, and the period buttons are back up the page.
 *
 * Naming a key fixes both halves at once: with a modifier set, ECharts leaves
 * a plain wheel alone entirely -- no preventDefault, so the page scrolls as it
 * would over prose -- and zooms only while the key is down. `ctrl` is the
 * convention a reader arrives with, from maps and from every other charting
 * library. It costs the browser's own ctrl-and-wheel page zoom while the
 * pointer is over a chart, which is the trade; the keyboard and the browser
 * menu still zoom the page, so no way of doing it is taken away.
 *
 * Built here rather than written out three times because the three charts on
 * the dashboard are joined by `echarts.connect`, and three copies of an option
 * they have to agree about is three chances to disagree.
 */
export const ZOOM_KEY = "ctrl";

export function insideZoom(filterMode) {
  return [{
    type: "inside", xAxisIndex: 0, filterMode, zoomOnMouseWheel: ZOOM_KEY,
  }];
}

export function lineChart({ data, colour, format, view, scale, unit, zoom = true, running = null }) {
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
    dataZoom: zoom ? insideZoom("filter") : [],
    series: [{
      type: "line", data, symbol: "none",
      lineStyle: { width: 1.5, color: colour }, itemStyle: { color: colour },
      markArea: inProgress(running),
    }],
  };
}

/** Zero, drawn across the plot, for a series read by which side of it it is on. */
export function zeroLine() {
  return {
    silent: true, symbol: "none", label: { show: false },
    lineStyle: { color: token("--muted"), type: "solid", width: 1 },
    data: [{ yAxis: 0 }],
  };
}

/**
 * A line that goes either side of zero, such as a change from day to day.
 *
 * Always linear: a log axis has no zero and nothing below it. Zero is drawn,
 * because which side of it the line is on is what the chart is read for, and
 * the days stay at the bottom rather than following it up the plot.
 */
export function changeChart(options) {
  const chart = lineChart({ ...options, scale: "linear" });
  chart.xAxis.axisLine.onZero = false;
  chart.series[0].markLine = zeroLine();
  return chart;
}

/**
 * How much room to leave above the highest point and below the lowest.
 *
 * A log axis left to itself rounds out to whole powers of ten: sixty days of a
 * price that moved by a third then sit in a fifth of the panel with the rest
 * empty. A line survives that, being a shape either way. A candle does not,
 * because the whole of what a candle says is how tall it is and where its body
 * sits inside that.
 *
 * Returned as the pair of callbacks ECharts wants, which are handed the extent
 * of the data still on screen -- so the fit follows the zoom.
 */
export function fitted(scale) {
  const room = 0.06;
  if (scale === "linear") {
    return {
      min: ({ min, max }) => min - (max - min) * room,
      max: ({ min, max }) => max + (max - min) * room,
    };
  }
  // The same proportion of the axis, which on a log axis is a ratio rather
  // than a distance. Guarded because a log axis has no room for a zero.
  const factor = ({ min, max }) => (min > 0 ? (max / min) ** room : 1);
  return {
    min: (extent) => (extent.min > 0 ? extent.min / factor(extent) : extent.min),
    max: (extent) => (extent.min > 0 ? extent.max * factor(extent) : extent.max),
  };
}

/**
 * Daily candles: what each day opened at, reached either way, and closed at.
 *
 * A line of closes says where the price got to. A candle says what the day did
 * to get there, which is the thing the similarity search compares days by, so
 * a reader checking a match against the chart is looking at the same shape the
 * search was reading.
 *
 * Up days are hollow and down days are filled, both outlined in the one
 * accent. Red and green are the convention and are not available: there is no
 * red and no green among the tokens, a chart may not invent a colour, and a
 * difference carried by fill rather than hue survives being colourblind and
 * being printed.
 */
export function candleChart({ data, view, scale, unit, zoom = true, running = null }) {
  const edge = token("--accent");
  // The running day is the one point whose shape is still changing, so it is
  // drawn as an outline: the body is where the price has been so far today.
  const points = running === null ? data : data.map((point) => (point[0] === running
    ? { value: point, itemStyle: { borderType: "dashed", borderColor: edge, color: token("--panel") } }
    : point));
  const { min, max } = fitted(scale);
  return {
    ...common(view),
    tooltip: {
      ...common(view).tooltip,
      formatter: (params) => {
        const point = params.find((one) => one.seriesType === "candlestick") ?? params[0];
        // The value, not the item. ECharts hands a formatter the item exactly
        // as the series was given it, so for the running day that is the
        // wrapper carrying the dashed outline rather than the five numbers,
        // and destructuring it threw on every move of the pointer. A throw
        // here leaves the tooltip stuck on the last day it managed to draw, so
        // the chart stops answering: the value is read whatever the item is.
        const [when, open, close, low, high] = point.value;
        const line = (name, value) => `${name} <strong>${unit(value)}</strong>`;
        return [
          new Date(when).toISOString().slice(0, 10),
          line("open", open), line("high", high),
          line("low", low), line("close", close),
        ].join("<br>");
      },
    },
    grid: { left: 64, right: 16, top: 12, bottom: 28 },
    yAxis: {
      // A log axis cannot show a zero, so a linear one is offered for the days
      // a reader wants differences rather than ratios.
      type: scale === "linear" ? "value" : "log",
      min, max,
      // The number, not the number and its unit. `unit` here put " USDT" on
      // every label, and the grid's `left` is a fixed 64 with no
      // `containLabel`, so a label too wide for it is cut rather than given
      // room -- from the left, the labels being right-aligned to the axis. The
      // axis read "6.4k USDT" and "9.7k USDT" beside a card reading 47,078
      // USDT, which is the one contradiction this chart must never show: it is
      // what a reader checks the headline figure against. The unit is in the
      // subtitle, where the design rules put it, and in the tooltip, which is
      // read one value at a time and has room.
      axisLabel: { color: token("--muted"), fontSize: 12, formatter: compact },
      splitLine: { lineStyle: { color: token("--line") } },
    },
    // 'filter' drops the points outside the window, which is what lets the
    // axis fit the period on screen instead of all of history.
    dataZoom: zoom ? insideZoom("filter") : [],
    series: [{
      type: "candlestick",
      data: points,
      markArea: inProgress(running),
      itemStyle: {
        color: token("--panel"), color0: edge,
        borderColor: edge, borderColor0: edge, borderWidth: 1,
      },
      // Years of daily candles at once are narrower than a pixel each. Batched
      // rather than refused: zoomed out they read as the range the price held,
      // and the reader who wants candles zooms in.
      large: true, largeThreshold: 600,
    }],
  };
}

/**
 * How much one step up a log axis of these buckets multiplies by: ten, or a
 * hundred where they span ten powers of ten and more. ECharts goes from a label
 * at each power to one at every tenth there, and rounds the ends as widely: an
 * amount of bitcoin was drawn from 1e-10 to ten billion.
 */
export function logBaseFor(buckets) {
  let [min, max] = [Infinity, 0];
  for (const { counts } of buckets) {
    for (const count of counts) {
      if (count > 0 && count < min) min = count;
      if (count > max) max = count;
    }
  }
  if (max === 0) return 10;
  return Math.ceil(Math.log10(max)) - Math.floor(Math.log10(min)) >= 10 ? 100 : 10;
}

export function bandsChart({
  labels, buckets, view, scale = "log", zoom = true, running = null, text = grouped.format,
}) {
  const colours = ramp(labels.length);
  const narrow = view.width < 640;
  const log = scale === "log";
  return {
    ...common(view),
    tooltip: {
      ...common(view).tooltip,
      // The points answer for themselves, so this survives a redraw at another
      // level of detail -- which only the series are rebuilt for.
      formatter: (params) => bandsTooltip(params, text),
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
      logBase: logBaseFor(buckets),
      axisLabel: { color: token("--muted"), fontSize: 12, formatter: (value) => compact(value) },
      splitLine: { lineStyle: { color: token("--line") } },
    },
    // 'none' because the bands are bucketed to the window already: holding
    // fewer points is what keeps this chart quick, not filtering it.
    dataZoom: zoom ? insideZoom("none") : [],
    // No sampling. LTTB picks different points per series, and eight bands
    // sampled separately no longer agree about which months exist.
    series: labels.map((label, index) => ({
      name: label, type: "line", symbol: "none",
      lineStyle: { width: 2, color: colours[index] }, itemStyle: { color: colours[index] },
      // Not connected across a gap: a band that saw nothing for a year did not
      // quietly carry on, and a line drawn through it would say it did.
      connectNulls: false,
      data: bandPoints(buckets, index, { blankZero: log }),
      // On the first band only: eight copies of one band is one band, drawn
      // eight times at eight times the cost.
      markArea: index === 0 ? inProgress(running) : undefined,
    })),
  };
}

/**
 * ECharts, once it is on the page. The dashboard loads it with a script tag
 * because every one of its charts is a chart; an article usually has none, and
 * a megabyte fetched for an article with no chart in it is a megabyte nobody
 * asked for.
 */
// Resolved against this module, not against the page. A script tag's `src` is
// relative to the *document*, so the bare "lib/echarts.min.js" this used to
// default to was right only for a page served out of `viewer/` and a 404 from
// any other depth -- found by the 11.2a spike, on a page one directory up.
// An article's page is about to live in its own folder, so the depth this
// quietly depended on is the thing that is changing.
const ECHARTS = new URL("lib/echarts.min.js", import.meta.url).href;

export function echartsReady(src = ECHARTS) {
  if (globalThis.echarts) return Promise.resolve(globalThis.echarts);
  return new Promise((resolve, reject) => {
    const tag = document.createElement("script");
    tag.src = src;
    tag.addEventListener("load", () => resolve(globalThis.echarts));
    tag.addEventListener("error", () => reject(new Error(`${src} could not be loaded`)));
    document.body.appendChild(tag);
  });
}
