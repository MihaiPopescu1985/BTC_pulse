// The pieces the explorer assembles charts from. Nothing here touches echarts:
// every function returns a plain option object, which is what makes them
// testable without a browser.
//
// What a chart is made of comes from the shared builders, so the explorer's
// tooltip, typeface and axes are the site's and not its own. The colours are
// read off the page at build time rather than written down, because a token
// resolves differently in light and in dark, and a chart built once would
// otherwise keep the mode it was built in.

import { ZOOM_KEY, compact, fitted, frame, precise, ramp, token, zeroLine } from "./plots.js";
import { axisOf, unitOf, unitSuffix } from "./features/units.js";

export const CANDLESTICK_LABEL = "Candlestick (OHLC)";

// How far along the ramp a line may start. Measured against a white panel: the
// light end of the ramp is the ground, and the first third of it is too close
// to the ground to read as a mark.
const LIGHTEST = 0.34;

// The four series that belong on the price scale. Anything else plotted beside
// a candlestick gets its own axis, or a z-score flattens the price into a line.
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
/** The candlestick is four series drawn as one, everywhere it is read. */
const expand = (names) => names.flatMap((name) => (name === CANDLESTICK_LABEL
  ? ["open", "high", "low", "close"]
  : [name]));

/**
 * The table's units, with the candlestick's own name among them.
 *
 * It is drawn as one series under a name no dataset holds, so the units table
 * has nothing filed under it: the subtitle called it a series whose unit
 * nobody had recorded, and its tooltip printed four bare numbers. It is in
 * whatever the close is in, the close being one of the four.
 */
export function unitsFor(payload) {
  const units = payload?.units ?? {};
  return units.close === undefined
    ? units
    : { ...units, [CANDLESTICK_LABEL]: units.close };
}

/** The ends these series are drawn between, if they all have the same ones. */
function endsOf(payload, names) {
  const units = unitsFor(payload);
  const ends = names.map((name) => unitOf(name, units)?.ends);
  return ends.length > 0 && ends.every((one) => one && one === ends[0]) ? ends[0] : null;
}

/**
 * Which scale these series can actually be drawn on, and what stopped them.
 *
 * A log axis has no zero and no negative. Most of this table does: a z-score
 * is signed by construction, a return is negative on half the days, and a run
 * of rising days is zero on every day that fell. Those stop it, and are
 * `blocked`.
 *
 * A count or an amount is different, because zero there means there was none.
 * One such day in 2009 would keep eighteen years on a linear axis, so those
 * days become gaps instead. The series that have them are `gaps`, for the
 * sentence under the chart: days dropped in silence look like data that does
 * not exist.
 *
 * An axis whose series all have ends of their own is always linear: the ends
 * are what they are read against, and nought is one of them.
 *
 * So "log" is a preference and this is what becomes of it. The series are read
 * whole rather than over the window on screen: an axis that changed kind
 * halfway through a drag would be worse than one that is linear throughout.
 */
export function scaleFor(payload, names, want = "log") {
  const units = unitsFor(payload);
  if (want !== "log" || endsOf(payload, names)) return { scale: "linear", blocked: [], gaps: [] };
  const blocked = [];
  const gaps = [];
  for (const name of expand(names)) {
    const lowest = numbers(payload.series[name])
      .reduce((least, value) => (value !== null && value < least ? value : least), Infinity);
    if (lowest > 0) continue;
    (lowest === 0 && unitOf(name, units)?.none ? gaps : blocked).push(name);
  }
  return blocked.length === 0
    ? { scale: "log", blocked, gaps }
    : { scale: "linear", blocked, gaps: [] };
}

export function extentOf(payload, names) {
  const days = payload.dates.length;
  if (days < 2) return { start: 0, end: 100 };
  const wanted = expand(names);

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

/**
 * One row per series under the day, each saying what it is in.
 *
 * Only the units that are units: a count of standard deviations or a share of
 * a range is in nothing, and " ratio" after the figure would be a unit made up
 * to fill the gap. Those are named in the sentence under the heading instead,
 * where there is room to say what they mean.
 *
 * A candlestick hands over four numbers in one row rather than a value, so it
 * is spelled out rather than run through the same line as the others.
 */
export function seriesTooltip(params, units = {}) {
  const rows = Array.isArray(params) ? params : [params];
  if (rows.length === 0) return "";
  const said = (name, value) => {
    if (value === null || value === undefined || Number.isNaN(value)) return "none";
    const suffix = unitSuffix(name, units);
    return `${precise(value)}${suffix === "" ? "" : ` ${suffix}`}`;
  };
  const head = String(rows[0].axisValueLabel ?? rows[0].axisValue ?? "");
  const lines = rows.map((row) => {
    const name = row.seriesName;
    if (row.seriesType === "candlestick" && Array.isArray(row.data)) {
      // Echarts hands a candlestick row back as [index, open, close, low, high].
      const [, open, close, low, high] = row.data;
      return `${name}<br>&nbsp;open <strong>${said(name, open)}</strong>`
        + ` &nbsp;high <strong>${said(name, high)}</strong>`
        + `<br>&nbsp;low <strong>${said(name, low)}</strong>`
        + ` &nbsp;close <strong>${said(name, close)}</strong>`;
    }
    const value = Array.isArray(row.value) ? row.value[1] : row.value;
    return `${name}: <strong>${said(name, value)}</strong>`;
  });
  return [head, ...lines].join("<br>");
}

/** Below this the plot is narrow enough that a generous margin is a cost. */
export const NARROW = 640;

export function optionBase(payload, { window = {}, scale = "linear", narrow = false } = {}) {
  const base = frame();
  return {
    ...base,
    backgroundColor: "transparent",
    // Scrolling rather than wrapping: a reader can pick twenty series, and a
    // legend that grows downwards eats the plot it is labelling. At 400px
    // even five wrapped onto the axis labels.
    //
    // It starts at the left edge now. Echarts' own toolbox used to sit there
    // -- box zoom, reset, save as image -- and is gone: nobody reached for it,
    // the zoom a reader uses is the slider and the wheel, and it had already
    // cost a fix of its own for landing on top of that slider.
    legend: { type: "scroll", top: 6, left: 8, right: 16 },
    // A cross rather than the site's line: this is the page for reading a
    // value off a series, and the other axis is what you are reading it at.
    //
    // The formatter is here for the unit. Echarts' own prints the number
    // bare, and bare is the one thing a reader of this page cannot afford:
    // any series can be drawn beside any other, so two rows of a tooltip are
    // routinely in different things.
    tooltip: {
      ...base.tooltip,
      axisPointer: { type: "cross" },
      formatter: (params) => seriesTooltip(params, unitsFor(payload)),
    },
    // The theme's containLabel means these are the room *outside* the axis
    // labels, not the room the labels are drawn in: 56 on the left reserved 56
    // empty pixels and then let the label claim its own width on top, so the
    // plot began 93px in while the panel's heading began at nothing. 8 leaves
    // a hair of air and gives the other 48 to the plot.
    //
    // The right is room for the last day of a series, which is the one a
    // reader came for and which was being drawn against the edge of the panel.
    // A narrow screen keeps what it had: forty-eight pixels there is an eighth
    // of the whole plot, and sixteen is too few to hold the last date label,
    // which is centred on its tick and hangs half its width past it.
    grid: { left: 8, right: narrow ? 28 : 48, top: 40, bottom: 64 },
    xAxis: {
      type: "category",
      data: payload.dates,
      boundaryGap: true,
    },
    yAxis: {
      type: scale === "log" ? "log" : "value",
      // Not from a zero: these series are read against each other, and a
      // common baseline nobody asked for flattens the one with the smaller
      // range into the axis.
      scale: true,
      // A log axis fitted to its data lands on numbers like 91478.43, and two
      // of those either side of a plot are a wall rather than a scale.
      axisLabel: { formatter: compact },
    },
    dataZoom: [
      // The key, for the reason `plots.js` gives: the wheel belongs to the
      // page. The explorer has a slider as well, so the wheel was never the
      // only way to zoom here -- but a reader scrolling past a chart does not
      // know which page they are on, and two behaviours would be worse than
      // either.
      { type: "inside", xAxisIndex: [0], filterMode: "filter", zoomOnMouseWheel: ZOOM_KEY, ...window },
      { type: "slider", xAxisIndex: [0], filterMode: "filter", bottom: 12, height: 26, ...window },
    ],
  };
}

function rightAxis(scale = "linear") {
  return {
    type: scale === "log" ? "log" : "value",
    scale: true,
    position: "right",
    axisLabel: { formatter: compact },
    splitLine: { show: false },
  };
}

/**
 * A colour for each line on one chart: the ramp the value bands already use,
 * one hue with the lightness changing and never a rainbow.
 *
 * It starts a third of the way along rather than at the light end. That end is
 * the ground -- it is what the dashboard shades the day in progress in -- and
 * a line drawn in it is invisible against a white panel. A floor rather than a
 * skipped step, because with twenty series a skipped step is back where it
 * started.
 *
 * The cost was chosen with it: a series changes shade when another joins it,
 * where a fixed hue per series would have kept it. This page is read one or
 * two series at a time, the legend names every line, and hovering one dims the
 * rest; a set of new hues would have been a louder site for it.
 */
export function lineColours(count) {
  // One line is the dark end outright, where the accent sits too: a chart with
  // a single series on it has no ordering to show, and the ramp's midpoint
  // would make a lone line look like one of several with the rest missing.
  if (count <= 1) return [ramp(2, LIGHTEST)[1]];
  return ramp(count, LIGHTEST);
}

export function lineSeries(name, payload, axisIndex = 0, colour = undefined, scale = "linear") {
  const data = numbers(payload.series[name]);
  return {
    name,
    type: "line",
    data: scale === "log" ? data.map((value) => (value === 0 ? null : value)) : data,
    yAxisIndex: axisIndex,
    showSymbol: false,
    smooth: false,
    connectNulls: false,
    lineStyle: { width: 1.7, color: colour },
    // The legend takes its mark from the item style, so a line that sets only
    // its line style is named in echarts' own palette in the one place a
    // reader goes to find out what a colour means.
    itemStyle: { color: colour },
    emphasis: { focus: "series" },
  };
}

/**
 * Draw zero for the lines that go either side of it.
 *
 * Every such line carries the mark, not only the first, so hiding one from the
 * legend does not take zero away from the others. Two axes have two zeros at
 * two heights, and nothing on the plot could say which is whose: when lines on
 * both go either side, neither is drawn, and stacking shows each its own.
 */
function markZero(lines) {
  const signed = lines.filter(({ data }) =>
    data.some((value) => value !== null && value < 0)
    && data.some((value) => value !== null && value > 0));
  if (new Set(signed.map((line) => line.yAxisIndex)).size !== 1) return lines;
  for (const line of signed) line.markLine = zeroLine();
  return lines;
}

export function hasCandlestick(payload) {
  return ["open", "high", "low", "close"].every((name) => Array.isArray(payload.series[name]));
}

/**
 * The same candles the dashboard draws: up days hollow, down days filled, both
 * outlined in the one accent.
 *
 * Red and green are the convention and are not available. There is no red and
 * no green among the tokens, a chart here may not invent a colour, and a
 * difference carried by fill rather than by hue survives being colourblind and
 * being printed. This page had its own pair, and a second pair that disagreed
 * with it, until the two charts that drew them were the same chart.
 */
export function candlestickSeries(payload) {
  const open = numbers(payload.series.open);
  const high = numbers(payload.series.high);
  const low = numbers(payload.series.low);
  const close = numbers(payload.series.close);
  const edge = token("--accent");
  return {
    name: CANDLESTICK_LABEL,
    type: "candlestick",
    // ECharts wants [open, close, low, high].
    data: payload.dates.map((_, index) => [open[index], close[index], low[index], high[index]]),
    itemStyle: {
      color: token("--panel"), color0: edge,
      borderColor: edge, borderColor0: edge, borderWidth: 1,
    },
    // Eighteen years of daily candles at once are narrower than a pixel each.
    // Batched rather than refused: zoomed out they read as the range the price
    // held, and a reader who wants candles zooms in.
    large: true,
    largeThreshold: 600,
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

  // One colour for both, and the ink rather than the accent: the candles under
  // them are the accent, and a zigzag drawn over its own data has to be
  // readable as something laid on top. Which way a leg goes is in its slope,
  // not in a hue -- and the pivots, which are points and have no slope, carry
  // their direction in the symbol.
  const colour = token("--ink");
  const style = {
    up: { name: "Swings up", symbol: "circle", pivotName: "Up pivots" },
    down: { name: "Swings down", symbol: "diamond", pivotName: "Down pivots" },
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
      lineStyle: { width: 1.6, color: colour, opacity: 0.95 },
      // The legend draws its mark from the item style, not the line style, so
      // without this the two swing entries came out in echarts' own green and
      // orange -- two colours from outside the tokens, in the one place a
      // reader goes to find out what a colour means.
      itemStyle: { color: colour },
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
      itemStyle: { color: colour, opacity: 0.95 },
      tooltip: { show: false },
      z: 9,
    });
  }
  return series;
}

/**
 * What axes a chart of these series comes to, before one is built.
 *
 * **The unit decides, and nothing else.** Series in the same unit are
 * comparable and belong against one scale; series in different units are not,
 * and an axis shared between them means nothing. This used to be a list of
 * four names -- open, high, low, close -- and it was wrong in both directions
 * at once. A moving average of the close is in the same USDT as the close and
 * was pushed to a second axis, scaled on its own, so the average a reader
 * draws to see where the price sits relative to it sat wherever its own range
 * put it. A price and an on-chain amount are in different things and shared
 * one, so bitcoin moved was drawn against a dollar scale.
 *
 * Two sides is all there is, so three units cannot be separated. The chart
 * draws them together rather than refusing, and the sentence under it says
 * what the axis cannot: stacking gives each series its own.
 *
 * The two sides take their scales separately, a price being positive where a
 * z-score is not. Exported because the panel's sentence has to name the scale,
 * and the sentence and the chart have to agree.
 */
export function axesFor(selected, payload, want = "log") {
  const units = unitsFor(payload);
  const withCandles = selected.includes(CANDLESTICK_LABEL) && hasCandlestick(payload);

  // In the order drawn, so the first unit picked is the one on the left.
  //
  // Everything undeclared shares one group rather than each taking its own.
  // Grouping by a unit nobody wrote down would split two series that are in
  // the same thing, and the page would answer a gap in its own records by
  // drawing a second axis -- worse than the single axis it had before, and
  // for a reason a reader cannot see. The subtitle says the records are
  // short; the chart does not also rearrange itself over it.
  // Grouped by axis rather than by unit: see `axisOf`. Two series described
  // differently can still be in the same thing, and a second y-axis grown
  // over a difference in wording is a second y-axis for no reason.
  const groups = [];
  for (const name of selected) {
    const unit = axisOf(name, units);
    const group = groups.find((one) => one.unit === unit);
    if (group) group.names.push(name);
    else groups.push({ unit, names: [name] });
  }

  const side = (names) => ({ ...scaleFor(payload, names, want), names });
  if (groups.length === 2) {
    return {
      left: side(groups[0].names),
      right: side(groups[1].names),
      candles: withCandles,
      units: groups.length,
    };
  }
  return {
    left: side(selected),
    right: null,
    candles: withCandles,
    // Three or more, which two sides cannot hold apart.
    units: groups.length,
  };
}

/**
 * Both ends of the axis: the ones the unit has, whatever is on screen, or the
 * data on screen and six per cent.
 *
 * A log axis left to itself rounds out to whole powers of ten. The dashboard
 * fits only its candles, on the grounds that a line is a shape either way --
 * which holds when the line is the only one on the chart and spans decades. It
 * does not hold here: five moving averages of one price, drawn between ten
 * thousand and a hundred thousand, sat in the top fifth of the panel with four
 * fifths of it empty, and the question this page exists to answer is whether
 * two series move together.
 *
 * On a linear axis it is what `scale: true` already does, with the room
 * written down rather than left to echarts.
 */
function fitFor(axis, payload) {
  const ends = endsOf(payload, axis.names);
  return ends ? { min: ends[0], max: ends[1] } : fitted(axis.scale);
}

/** Everything the user picked, on one chart. */
export function overlayOption(selected, payload,
  { swings = null, showPivots = false, window, scale = "linear", narrow = false } = {}) {
  const axes = axesFor(selected, payload, scale);
  const option = optionBase(payload, {
    window: window ?? extentOf(payload, selected), scale: axes.left.scale, narrow,
  });
  Object.assign(option.yAxis, fitFor(axes.left, payload));
  const withCandles = axes.candles;
  const lineNames = selected.filter((name) => name !== CANDLESTICK_LABEL);

  option.series = [];
  if (withCandles) option.series.push(candlestickSeries(payload));

  if (axes.right) {
    const right = rightAxis(axes.right.scale);
    if (endsOf(payload, axes.right.names)) Object.assign(right, fitFor(axes.right, payload));
    option.yAxis = [option.yAxis, right];
  }

  const colours = lineColours(lineNames.length);
  option.series.push(...markZero(lineNames.map((name, index) => {
    const right = axes.right?.names.includes(name) ?? false;
    const { scale: drawn } = right ? axes.right : axes.left;
    return lineSeries(name, payload, right ? 1 : 0, colours[index], drawn);
  })));

  if (withCandles && swings) {
    option.series.push(...swingSeries(payload, swings, showPivots));
  }
  return option;
}

/** One chart per picked series, each on its own scale. */
export function singleSeriesOption(name, payload,
  { swings = null, showPivots = false, window, scale = "linear", narrow = false } = {}) {
  const axes = axesFor([name], payload, scale);
  const option = optionBase(payload, {
    window: window ?? extentOf(payload, [name]), scale: axes.left.scale, narrow,
  });
  Object.assign(option.yAxis, fitFor(axes.left, payload));
  option.legend = { show: false };
  const isCandles = axes.candles;
  option.series = isCandles
    ? [candlestickSeries(payload)]
    : markZero([lineSeries(name, payload, 0, lineColours(1)[0], axes.left.scale)]);
  if (isCandles && swings) {
    option.series.push(...swingSeries(payload, swings, showPivots));
  }
  return option;
}
