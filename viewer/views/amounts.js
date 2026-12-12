// The total of every transaction output per day, as published.

import { DATASETS, fetchJson, readAmounts } from "../data.js";

export const id = "amounts";
export const label = "Output totals";
export const title = "Daily transaction output totals";
export const description =
  "Every output of every transaction in a day, summed. Read straight from the published amounts dataset.";

export async function load() {
  return { amounts: readAmounts(await fetchJson(DATASETS.amounts)), source: DATASETS.amounts };
}

export function buildOption(data) {
  const rows = data.amounts;
  return {
    animation: false,
    tooltip: { trigger: "axis", axisPointer: { type: "cross" } },
    toolbox: {
      feature: { dataZoom: { yAxisIndex: "none" }, restore: {}, saveAsImage: {} },
    },
    grid: { left: "3%", right: "4%", bottom: 70, containLabel: true },
    xAxis: { type: "category", data: rows.map((row) => row.date) },
    yAxis: { type: "value", name: "BTC", scale: true },
    dataZoom: [
      { type: "slider", xAxisIndex: 0, filterMode: "filter", start: 80, end: 100 },
      { type: "inside", xAxisIndex: 0, filterMode: "filter", start: 80, end: 100 },
    ],
    series: [
      {
        name: "Output total",
        type: "line",
        data: rows.map((row) => row.amount),
        smooth: true,
        symbol: "none",
        areaStyle: {},
      },
    ],
  };
}
