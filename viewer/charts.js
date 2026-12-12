// The pieces the explorer assembles charts from. Nothing here touches the
// document or echarts: every function returns a plain option or series object,
// which is what makes them testable without a browser.

export const CANDLESTICK_LABEL = "Candlestick (OHLC)";

// The four series that belong on the price scale. Anything else plotted beside
// a candlestick gets its own axis, or a z-score flattens the price into a line.
const PRICE_SCALE = new Set(["open", "high", "low", "close"]);

const AXIS_LINE = { lineStyle: { color: "#5b6b82" } };
const AXIS_LABEL = { color: "#c3cfe2" };

export function numbers(values) {
  if (!Array.isArray(values)) return [];
  return values.map((value) => (Number.isFinite(value) ? value : null));
}

export function optionBase(title, payload) {
  return {
    animation: false,
    backgroundColor: "transparent",
    title: {
      text: title,
      left: 14,
      top: 10,
      textStyle: { color: "#e9f0fb", fontSize: 13, fontWeight: 700 },
    },
    legend: { top: 10, right: 16, textStyle: { color: "#d0dbed" } },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "cross" },
      backgroundColor: "rgba(10, 14, 20, 0.96)",
      borderColor: "rgba(255,255,255,0.12)",
      textStyle: { color: "#eff6ff" },
    },
    grid: { left: 56, right: 28, top: 56, bottom: 76 },
    xAxis: {
      type: "category",
      data: payload.dates,
      boundaryGap: true,
      axisLine: AXIS_LINE,
      axisLabel: AXIS_LABEL,
    },
    yAxis: {
      type: "value",
      scale: true,
      axisLine: AXIS_LINE,
      splitLine: { lineStyle: { color: "rgba(255,255,255,0.08)" } },
      axisLabel: AXIS_LABEL,
    },
    dataZoom: [
      { type: "inside", xAxisIndex: [0], filterMode: "filter" },
      {
        type: "slider",
        xAxisIndex: [0],
        filterMode: "filter",
        bottom: 22,
        height: 28,
        borderColor: "rgba(255,255,255,0.08)",
        backgroundColor: "rgba(255,255,255,0.04)",
        fillerColor: "rgba(86, 182, 255, 0.22)",
        moveHandleStyle: { color: "#88cdfd" },
      },
    ],
    toolbox: {
      right: 16,
      bottom: 18,
      iconStyle: { borderColor: "#cbd7ea" },
      feature: { dataZoom: { yAxisIndex: "none" }, restore: {}, saveAsImage: {} },
    },
  };
}

function rightAxis() {
  return {
    type: "value",
    scale: true,
    position: "right",
    axisLine: AXIS_LINE,
    splitLine: { show: false },
    axisLabel: AXIS_LABEL,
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
export function overlayOption(selected, payload, { swings = null, showPivots = false } = {}) {
  const option = optionBase("Overlay", payload);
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
export function singleSeriesOption(name, payload, { swings = null, showPivots = false } = {}) {
  const option = optionBase(name, payload);
  option.legend = { show: false };
  const isCandles = name === CANDLESTICK_LABEL && hasCandlestick(payload);
  option.series = isCandles ? [candlestickSeries(payload)] : [lineSeries(name, payload)];
  if (isCandles && swings) {
    option.series.push(...swingSeries(payload, swings, showPivots));
  }
  return option;
}
