// The pieces the explorer assembles charts from. Nothing here touches echarts:
// every function returns a plain option object, which is what makes them
// testable without a browser.
//
// What a chart is made of comes from the shared builders, so the explorer's
// tooltip, typeface and axes are the site's and not its own. The colours are
// read off the page at build time rather than written down, because a token
// resolves differently in light and in dark, and a chart built once would
// otherwise keep the mode it was built in.

import { frame, token } from "./plots.js";

export const CANDLESTICK_LABEL = "Candlestick (OHLC)";

// The four series that belong on the price scale. Anything else plotted beside
// a candlestick gets its own axis, or a z-score flattens the price into a line.
const PRICE_SCALE = new Set(["open", "high", "low", "close"]);

/**
 * The site's colours as an ECharts theme.
 *
 * A theme rather than an option, because the charts on this page are not all
 * built here: each view assembles its own, and one that forgot a colour would
 * fall back to ECharts' defaults, which are drawn for a white page. Registered
 * again before every draw, since a token resolves differently in light and in
 * dark and the answer has to be the one that holds now.
 */
export function pulseTheme() {
  const axis = {
    axisLine: { lineStyle: { color: token("--line") } },
    axisTick: { lineStyle: { color: token("--line") } },
    axisLabel: { color: token("--muted") },
    splitLine: { lineStyle: { color: token("--line") } },
    // Banding behind the plot is decoration, and it reads as a slab of the
    // wrong colour on a dark page.
    splitArea: { show: false },
  };
  return {
    backgroundColor: "transparent",
    textStyle: { color: token("--ink") },
    title: { textStyle: { color: token("--ink") } },
    legend: { textStyle: { color: token("--ink") } },
    categoryAxis: axis,
    valueAxis: axis,
    timeAxis: axis,
    logAxis: axis,
    tooltip: {
      backgroundColor: token("--panel"),
      borderColor: token("--line"),
      textStyle: { color: token("--ink") },
    },
    dataZoom: {
      borderColor: token("--line"),
      backgroundColor: token("--panel"),
      fillerColor: translucent(token("--accent"), 0.22),
      handleStyle: { color: token("--panel"), borderColor: token("--accent") },
      moveHandleStyle: { color: token("--accent") },
      textStyle: { color: token("--muted") },
    },
    toolbox: { iconStyle: { borderColor: token("--muted") } },
    // An axis label is as wide as the number it holds, and at 400px a grid
    // measured in pixels from the edge cuts it in half. Letting the labels
    // claim their own room is one answer for every chart on the page.
    grid: { containLabel: true },
  };
}

/**
 * A token colour at partial strength, for a fill that has to let what is under
 * it show through. The tokens resolve to rgb(), so this is a substitution.
 */
function translucent(colour, alpha) {
  const parts = (colour.match(/\d+(\.\d+)?/g) || []).slice(0, 3);
  return parts.length === 3 ? `rgba(${parts.join(", ")}, ${alpha})` : colour;
}

export function numbers(values) {
  if (!Array.isArray(values)) return [];
  return values.map((value) => (Number.isFinite(value) ? value : null));
}

/**
 * The shape every chart on this page has: what is drawn is the caller's.
 *
 * It carries no title. Each chart sits in a panel whose heading says what it
 * is, and a title inside the plot repeated that heading an inch below itself.
 */
/**
 * The stretch of the axis the named series actually occupy, as the percentages
 * a zoom is written in.
 *
 * One table of everything means one axis, and the axis runs from the first
 * on-chain day in 2009. A reader who picks a price series would otherwise be
 * shown eight years of empty plot before the data starts, and the shape they
 * came to look at squeezed into what is left.
 */
export function extentOf(payload, names) {
  const days = payload.dates.length;
  if (days < 2) return { start: 0, end: 100 };
  const wanted = names.flatMap((name) => (name === CANDLESTICK_LABEL
    ? ["open", "high", "low", "close"]
    : [name]));

  let first = days;
  let last = -1;
  for (const name of wanted) {
    const values = payload.series[name];
    if (!Array.isArray(values)) continue;
    for (let index = 0; index < values.length; index += 1) {
      if (values[index] === null || !Number.isFinite(values[index])) continue;
      if (index < first) first = index;
      if (index > last) last = index;
    }
  }
  if (last < first) return { start: 0, end: 100 };
  const share = (index) => (index / (days - 1)) * 100;
  return { start: share(first), end: share(last) };
}

/**
 * The zoom a named period asks for, as the percentages a dataZoom is written
 * in. With no period named at all it is the extent of what is picked: a link
 * that says nothing about the days means "wherever the data is", which is the
 * view the page opens on.
 *
 * Once either end is named it is a period and not an extent, so the end that
 * was not named is the end of the axis rather than the end of the data. A
 * reader who asked for everything after 2020 asked for everything after 2020.
 */
export function windowFor(payload, names, { from = null, to = null } = {}) {
  if (from === null && to === null) return extentOf(payload, names);
  const days = payload.dates;
  if (days.length < 2) return { start: 0, end: 100 };
  const share = (index) => (index / (days.length - 1)) * 100;
  const a = from === null ? 0 : share(firstFrom(days, from));
  const b = to === null ? 100 : share(lastTo(days, to));
  // A period that falls inside a gap in the days snaps outwards to the days
  // either side of it, which can cross the two ends over. The gap is what was
  // asked for, so the gap is what is shown, rather than an inverted window
  // echarts would read as the whole axis.
  return { start: Math.min(a, b), end: Math.max(a, b) };
}

/** The first day at or after `day`, or the last day there is. */
function firstFrom(days, day) {
  const found = days.findIndex((one) => one >= day);
  return found === -1 ? days.length - 1 : found;
}

/** The last day at or before `day`, or the first day there is. */
function lastTo(days, day) {
  for (let index = days.length - 1; index >= 0; index -= 1) {
    if (days[index] <= day) return index;
  }
  return 0;
}

/**
 * The days a zoom is showing, which is what a link writes down.
 *
 * The inverse of windowFor on the same grid, so a day a link names comes back
 * as itself. A percentage between two days resolves to the nearer of them: the
 * axis has no half days on it, and the window is reported as the days it
 * actually covers.
 */
export function daysIn(payload, zoom = {}) {
  const days = payload.dates;
  if (days.length === 0) return { from: null, to: null };
  const at = (percent) => {
    const index = Math.round(((percent ?? 0) / 100) * (days.length - 1));
    return days[Math.min(days.length - 1, Math.max(0, index))];
  };
  return { from: at(zoom.start ?? 0), to: at(zoom.end ?? 100) };
}

export function optionBase(payload, window = {}) {
  const base = frame();
  return {
    ...base,
    backgroundColor: "transparent",
    // Scrolling rather than wrapping: a reader can pick twenty series, and a
    // legend that grows downwards eats the plot it is labelling. At 400px
    // even five wrapped onto the axis labels.
    legend: { type: "scroll", top: 6, left: 104, right: 16 },
    // A cross rather than the site's line: this is the page for reading a
    // value off a series, and the other axis is what you are reading it at.
    tooltip: { ...base.tooltip, axisPointer: { type: "cross" } },
    grid: { left: 56, right: 28, top: 40, bottom: 64 },
    xAxis: {
      type: "category",
      data: payload.dates,
      boundaryGap: true,
    },
    yAxis: {
      type: "value",
      scale: true,
    },
    dataZoom: [
      { type: "inside", xAxisIndex: [0], filterMode: "filter", ...window },
      { type: "slider", xAxisIndex: [0], filterMode: "filter", bottom: 12, height: 26, ...window },
    ],
    // Top left, where the title used to be: along the bottom it sat on the
    // zoom slider, and the slider is the one a reader reaches for.
    toolbox: {
      left: 8,
      top: 4,
      feature: { dataZoom: { yAxisIndex: "none" }, restore: {}, saveAsImage: {} },
    },
  };
}

function rightAxis() {
  return {
    type: "value",
    scale: true,
    position: "right",
    splitLine: { show: false },
  };
}

export function lineSeries(name, payload, axisIndex = 0) {
  return {
    name,
    type: "line",
    data: numbers(payload.series[name]),
    yAxisIndex: axisIndex,
    showSymbol: false,
    smooth: false,
    connectNulls: false,
    lineStyle: { width: 1.7 },
    emphasis: { focus: "series" },
  };
}

export function hasCandlestick(payload) {
  return ["open", "high", "low", "close"].every((name) => Array.isArray(payload.series[name]));
}

export function candlestickSeries(payload) {
  const open = numbers(payload.series.open);
  const high = numbers(payload.series.high);
  const low = numbers(payload.series.low);
  const close = numbers(payload.series.close);
  return {
    name: CANDLESTICK_LABEL,
    type: "candlestick",
    // ECharts wants [open, close, low, high].
    data: payload.dates.map((_, index) => [open[index], close[index], low[index], high[index]]),
    itemStyle: {
      color: "#2ecc71",
      color0: "#ff5c6c",
      borderColor: "#2ecc71",
      borderColor0: "#ff5c6c",
    },
    emphasis: { focus: "series" },
  };
}

/**
 * Each swing as a line from its start pivot to its end pivot, up and down kept
 * apart so they can be coloured and toggled separately. A swing whose dates are
 * not both in the payload is skipped rather than drawn at the wrong place.
 */
export function swingSeries(payload, swings, showPivots = false) {
  if (!Array.isArray(swings) || swings.length === 0) return [];

  const highs = numbers(payload.series.high);
  const lows = numbers(payload.series.low);
  const indexOfDate = new Map(payload.dates.map((date, index) => [date, index]));
  const segments = { up: [], down: [] };
  const pivots = { up: [], down: [] };

  for (const swing of swings) {
    const startIndex = indexOfDate.get(swing.start_date);
    const endIndex = indexOfDate.get(swing.end_date);
    if (startIndex == null || endIndex == null) continue;

    const direction = swing.direction === "up" ? "up" : "down";
    // An upswing runs from a low to a high, a downswing the other way.
    const startPrice = direction === "up" ? lows[startIndex] : highs[startIndex];
    const endPrice = direction === "up" ? highs[endIndex] : lows[endIndex];
    if (startPrice == null || endPrice == null) continue;

    // The null breaks the line, so consecutive swings do not join up.
    segments[direction].push([swing.start_date, startPrice], [swing.end_date, endPrice], null);
    if (showPivots) {
      pivots[direction].push([swing.start_date, startPrice], [swing.end_date, endPrice]);
    }
  }

  const style = {
    up: { colour: "#7ff0a5", name: "Swings up", symbol: "circle", pivotName: "Up pivots" },
    down: { colour: "#ff8a96", name: "Swings down", symbol: "diamond", pivotName: "Down pivots" },
  };

  const series = [];
  for (const direction of ["up", "down"]) {
    if (segments[direction].length === 0) continue;
    series.push({
      name: style[direction].name,
      type: "line",
      yAxisIndex: 0,
      data: segments[direction],
      showSymbol: false,
      connectNulls: false,
      lineStyle: { width: 1.6, color: style[direction].colour, opacity: 0.95 },
      emphasis: { focus: "series" },
      z: 8,
    });
  }
  for (const direction of ["up", "down"]) {
    if (!showPivots || pivots[direction].length === 0) continue;
    series.push({
      name: style[direction].pivotName,
      type: "scatter",
      yAxisIndex: 0,
      data: pivots[direction],
      symbol: style[direction].symbol,
      symbolSize: 5,
      itemStyle: { color: style[direction].colour, opacity: 0.95 },
      tooltip: { show: false },
      z: 9,
    });
  }
  return series;
}

/** Everything the user picked, on one chart. */
export function overlayOption(selected, payload, { swings = null, showPivots = false, window } = {}) {
  const option = optionBase(payload, window ?? extentOf(payload, selected));
  const withCandles = selected.includes(CANDLESTICK_LABEL) && hasCandlestick(payload);
  const lineNames = selected.filter((name) => name !== CANDLESTICK_LABEL);

  option.series = [];
  if (withCandles) option.series.push(candlestickSeries(payload));

  // A second axis only once something that is not a price shares the chart.
  const needsSecondAxis = withCandles && lineNames.some((name) => !PRICE_SCALE.has(name));
  if (needsSecondAxis) option.yAxis = [option.yAxis, rightAxis()];

  for (const name of lineNames) {
    option.series.push(
      lineSeries(name, payload, needsSecondAxis && !PRICE_SCALE.has(name) ? 1 : 0),
    );
  }

  if (withCandles && swings) {
    option.series.push(...swingSeries(payload, swings, showPivots));
  }
  return option;
}

/** One chart per picked series, each on its own scale. */
export function singleSeriesOption(name, payload, { swings = null, showPivots = false, window } = {}) {
  const option = optionBase(payload, window ?? extentOf(payload, [name]));
  option.legend = { show: false };
  const isCandles = name === CANDLESTICK_LABEL && hasCandlestick(payload);
  option.series = isCandles ? [candlestickSeries(payload)] : [lineSeries(name, payload)];
  if (isCandles && swings) {
    option.series.push(...swingSeries(payload, swings, showPivots));
  }
  return option;
}
