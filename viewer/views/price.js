// Daily price as candlesticks, with moving averages over the closes and volume
// on its own panel below.

import { DATASETS, fetchJson, readPrice } from "../data.js";

export const id = "price";
export const label = "Price";
export const title = "BTC daily price";
export const description =
  "Candlesticks with moving averages over the close, and volume below. Read straight from the published price dataset.";

const MA_WINDOWS = [5, 10, 20, 30];

/**
 * A simple moving average, left empty until the window is full.
 *
 * Kept as a running sum rather than a sum per position: over nine thousand days
 * and four windows the difference is not academic.
 */
export function movingAverage(values, window) {
  const out = new Array(values.length).fill(null);
  let sum = 0;
  for (let index = 0; index < values.length; index += 1) {
    sum += values[index];
    if (index >= window) sum -= values[index - window];
    if (index >= window - 1) out[index] = sum / window;
  }
  return out;
}

export async function load() {
  return { price: readPrice(await fetchJson(DATASETS.price)), source: DATASETS.price };
}

export function buildOption(data) {
  const rows = data.price;
  const dates = rows.map((row) => row.date);
  const closes = rows.map((row) => row.close);
  // ECharts candlesticks take [open, close, low, high], in that order.
  const candles = rows.map((row) => [row.open, row.close, row.low, row.high]);
  // The third value colours the bar: up days red, down days green, matching the
  // visualMap below.
  const volumes = rows.map((row, index) => [
    index,
    row.volume,
    row.close >= row.open ? 1 : -1,
  ]);

  const averages = MA_WINDOWS.map((window) => ({
    name: `MA${window}`,
    type: "line",
    data: movingAverage(closes, window),
    smooth: true,
    symbol: "none",
    lineStyle: { width: 1 },
  }));

  return {
    animation: false,
    legend: {
      bottom: 10,
      left: "center",
      data: ["Price", ...MA_WINDOWS.map((window) => `MA${window}`)],
    },
    tooltip: { trigger: "axis", axisPointer: { type: "cross" } },
    axisPointer: { link: [{ xAxisIndex: "all" }] },
    toolbox: {
      feature: { dataZoom: { yAxisIndex: false }, restore: {}, saveAsImage: {} },
    },
    visualMap: {
      show: false,
      seriesIndex: MA_WINDOWS.length + 1,
      dimension: 2,
      pieces: [
        { value: 1, color: "#ec0000" },
        { value: -1, color: "#00da3c" },
      ],
    },
    grid: [
      { left: "10%", right: "8%", height: "50%" },
      { left: "10%", right: "8%", top: "63%", height: "16%" },
    ],
    xAxis: [
      {
        type: "category",
        data: dates,
        boundaryGap: false,
        axisLine: { onZero: false },
        splitLine: { show: false },
        min: "dataMin",
        max: "dataMax",
      },
      {
        type: "category",
        gridIndex: 1,
        data: dates,
        boundaryGap: false,
        axisLine: { onZero: false },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
        min: "dataMin",
        max: "dataMax",
      },
    ],
    yAxis: [
      { scale: true, splitArea: { show: true } },
      {
        scale: true,
        gridIndex: 1,
        splitNumber: 2,
        axisLabel: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { show: false },
      },
    ],
    dataZoom: [
      { type: "inside", xAxisIndex: [0, 1], start: 80, end: 100 },
      { type: "slider", xAxisIndex: [0, 1], top: "85%", start: 80, end: 100 },
    ],
    series: [
      {
        name: "Price",
        type: "candlestick",
        data: candles,
        itemStyle: {
          color: "#ec0000",
          color0: "#00da3c",
          borderColor: "#8a0000",
          borderColor0: "#008f28",
        },
      },
      ...averages,
      {
        name: "Volume",
        type: "bar",
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: volumes,
      },
    ],
  };
}
