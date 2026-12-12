// How many transactions fell in each value band, per day, stacked.

import { DATASETS, fetchJson, readTxSize } from "../data.js";

export const id = "bands";
export const label = "Value bands";
export const title = "Transactions per day by value band";
export const description =
  "Each transaction filed by the total of its outputs. Bands are in BTC, the last one open-ended. Read straight from the published dataset.";

export async function load() {
  return { txSize: readTxSize(await fetchJson(DATASETS.txSize)), source: DATASETS.txSize };
}

export function buildOption(data) {
  const { labels, rows } = data.txSize;
  return {
    animation: false,
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: { bottom: 10, left: "center" },
    toolbox: {
      feature: { dataZoom: { yAxisIndex: "none" }, restore: {}, saveAsImage: {} },
    },
    grid: { left: "3%", right: "4%", bottom: 90, containLabel: true },
    xAxis: { type: "category", data: rows.map((row) => row.date) },
    yAxis: { type: "value", name: "Transactions" },
    dataZoom: [
      { type: "slider", xAxisIndex: 0, filterMode: "filter", start: 90, end: 100 },
      { type: "inside", xAxisIndex: 0, filterMode: "filter", start: 90, end: 100 },
    ],
    series: labels.map((bandLabel, band) => ({
      name: bandLabel,
      type: "bar",
      stack: "total",
      data: rows.map((row) => row.counts[band]),
    })),
  };
}
