// The chart kinds an article's own results want, which a time series does not.
//
// Everything in plots.js plots a value against a day. These plot a value
// against a number or a name: a density against the return it was measured at,
// an autocorrelation against the lag it was measured at, a share against the
// group it was counted in, and a size against the year it was measured in. Nothing else about them
// is different -- same tokens, same frame, no animation, no zoom -- and like
// the builders next door they take points and return a plain ECharts option,
// so nothing here knows what an article or a dataset is.
//
// All are drawn from figures an analysis measured once and wrote down. There
// is no window to move and no dashboard chart that shows the same thing, which
// is why none of them carries a link out.

import { frame, token } from "./plots.js";

const decimals = (digits) => new Intl.NumberFormat("en-GB", {
  minimumFractionDigits: digits, maximumFractionDigits: digits,
});

/** A y-axis in the house style. */
function valueAxis({ format, scale = "linear", name = null }) {
  return {
    type: scale === "log" ? "log" : "value",
    name, nameLocation: "end", nameTextStyle: { color: token("--muted"), fontSize: 12 },
    axisLabel: { color: token("--muted"), fontSize: 12, formatter: format },
    splitLine: { lineStyle: { color: token("--line") } },
  };
}

function numberAxis({ format, min = null, max = null }) {
  return {
    type: "value", min, max,
    splitLine: { show: false },
    axisLine: { lineStyle: { color: token("--line") } },
    axisLabel: {
      color: token("--muted"), fontSize: 12, formatter: format, hideOverlap: true,
    },
  };
}

// A log axis cannot show a zero, and a histogram of returns is mostly zeroes
// out in the tails. Dropping them leaves a gap exactly where the data has one,
// which is the honest picture; keeping them would draw a floor that is not
// there.
const plottable = (points, scale) => (scale === "log"
  ? points.filter(([, y]) => y > 0)
  : points);

/**
 * A histogram of measured values with fitted curves over it.
 *
 * The bars are drawn as a step rather than as bar marks: with sixty bins on a
 * value axis, a step lands its risers on the bin edges, which is where a
 * histogram's edges are, and leaves the curves on top of it readable.
 *
 * @param {number[]} edges     bin edges, one more than there are bins
 * @param {number[]} density   measured density per bin
 * @param {Array<{name: string, values: number[], dashed?: boolean}>} curves
 */
export function histogramChart({ edges, density, curves = [], scale = "linear", width = 900 }) {
  const centres = density.map((unused, bin) => (edges[bin] + edges[bin + 1]) / 2);
  const measured = centres.map((x, bin) => [x, density[bin]]);
  const colours = [token("--ink"), token("--muted")];
  const names = ["measured", ...curves.map((curve) => curve.name)];

  return {
    ...frame(),
    tooltip: {
      ...frame().tooltip,
      valueFormatter: (value) => decimals(3).format(value),
    },
    grid: { left: width < 480 ? 48 : 64, right: 16, top: 44, bottom: 40 },
    legend: {
      top: 0, data: names,
      textStyle: { color: token("--muted"), fontSize: 12 },
      inactiveColor: token("--line"),
    },
    xAxis: numberAxis({ format: (value) => decimals(2).format(value) }),
    yAxis: valueAxis({ format: (value) => decimals(scale === "log" ? 3 : 1).format(value), scale }),
    dataZoom: [],
    series: [
      {
        name: "measured", type: "line", step: "middle", symbol: "none",
        data: plottable(measured, scale),
        lineStyle: { width: 1, color: token("--accent") },
        areaStyle: { color: token("--accent"), opacity: 0.25 },
        itemStyle: { color: token("--accent") },
      },
      // The fitted curves are references, not a second measurement, so they are
      // drawn as lines over the bars and the one that does not fit is dashed.
      ...curves.map((curve, index) => ({
        name: curve.name, type: "line", symbol: "none", smooth: false,
        data: plottable(centres.map((x, bin) => [x, curve.values[bin]]), scale),
        lineStyle: {
          width: 1.5,
          color: colours[index % colours.length],
          type: curve.dashed ? "dashed" : "solid",
        },
        itemStyle: { color: colours[index % colours.length] },
      })),
    ],
  };
}

/**
 * Autocorrelation against lag, with the band outside which a value is not
 * explained by chance alone.
 *
 * The band is two dashed lines rather than a shaded area: it widens with the
 * lag, so a reader is being asked to compare a stem against the line above it
 * at that lag, and a fill invites comparing areas instead.
 *
 * @param {Array<[number, number, number]>} points  lag, value, band half-width
 */
export function acfChart({ points, band = "95% band", width = 900 }) {
  const stems = points.map(([lag, value]) => [lag, value]);
  const upper = points.map(([lag, , half]) => [lag, half]);
  const lower = points.map(([lag, , half]) => [lag, -half]);
  const lags = points.map(([lag]) => lag);
  const at = new Map(points.map(([lag, value, half]) => [lag, { value, half }]));

  return {
    ...frame(),
    tooltip: {
      ...frame().tooltip,
      // One line about the lag the pointer is on, rather than three series
      // repeating a band the reader can already see.
      formatter: (params) => {
        const lag = Array.isArray(params) ? params[0].value[0] : params.value[0];
        const found = at.get(lag);
        if (!found) return "";
        return `lag ${lag}<br>${decimals(4).format(found.value)} `
          + `(${band} ±${decimals(4).format(found.half)})`;
      },
    },
    grid: { left: width < 480 ? 48 : 64, right: 16, top: 44, bottom: 40 },
    legend: {
      top: 0, data: ["autocorrelation", band],
      textStyle: { color: token("--muted"), fontSize: 12 },
      inactiveColor: token("--line"),
    },
    xAxis: numberAxis({
      format: (value) => String(value),
      min: Math.min(...lags) - 1,
      max: Math.max(...lags) + 1,
    }),
    yAxis: valueAxis({ format: (value) => decimals(2).format(value) }),
    dataZoom: [],
    series: [
      {
        name: "autocorrelation", type: "bar", data: stems, barWidth: 2,
        itemStyle: { color: token("--accent") },
      },
      {
        name: band, type: "line", data: upper, symbol: "none",
        lineStyle: { width: 1, type: "dashed", color: token("--muted") },
        itemStyle: { color: token("--muted") },
      },
      {
        // Not in the legend: it is the same band, below the line.
        name: `${band} (below)`, type: "line", data: lower, symbol: "none",
        lineStyle: { width: 1, type: "dashed", color: token("--muted") },
        itemStyle: { color: token("--muted") },
      },
    ],
  };
}

/**
 * One bar per group, saying what part of it was counted.
 *
 * The axis is the whole of a group, so half reads as half. Every bar carries
 * its own figure, because three numbers are not worth hovering for.
 *
 * @param {Array<[string, number, number]>} groups  name, how many, out of how many
 */
export function sharesChart({ groups, width = 900 }) {
  const percent = (share) => `${decimals(0).format(share * 100)}%`;
  return {
    ...frame(),
    tooltip: { show: false },
    grid: { left: width < 480 ? 104 : 128, right: 24, top: 12, bottom: 28 },
    xAxis: {
      ...numberAxis({ format: percent, min: 0, max: 1 }),
      splitLine: { lineStyle: { color: token("--line") } },
    },
    yAxis: {
      type: "category", inverse: true, data: groups.map(([name]) => name),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: token("--line") } },
      axisLabel: { color: token("--muted"), fontSize: 12 },
    },
    dataZoom: [],
    series: [{
      type: "bar", barWidth: "50%",
      data: groups.map(([, counted, total]) => counted / total),
      itemStyle: { color: token("--accent") },
      label: {
        show: true, position: "right", color: token("--ink"), fontSize: 14,
        formatter: ({ value }) => percent(value),
      },
    }],
  };
}

/**
 * One bar per year for a size measured in it, with a fitted line over them.
 *
 * The axis starts at zero, so a bar half as tall is half as much.
 *
 * @param {Array<[string, number]>} groups  the year, and the size as a fraction
 * @param {number[]} line  the fitted size in each year
 */
export function yearsChart({ groups, line, width = 900 }) {
  return barsUnderLine({ groups, line, width, bars: "each year", over: "fitted line", unit: "%" });
}

/**
 * One bar for each length of history, with what luck alone leaves over them.
 *
 * In points and not percent: a gap is a difference between two shares.
 *
 * @param {Array<[string, number]>} groups  the length, and its mean gap as a fraction
 * @param {number[]} line  the gap luck leaves at each length
 */
export function lengthsChart({ groups, line, width = 900 }) {
  const built = barsUnderLine({
    groups, line, width, bars: "mean gap", over: "luck alone", unit: "",
  });
  if (width >= 480) return built;
  // Seven names do not fit side by side on a phone, so each takes two lines.
  built.grid.bottom = 44;
  built.xAxis.axisLabel.formatter = (name) => name.replace(" ", "\n");
  return built;
}

/**
 * How often a predictor has to be right: one row for each distance ahead, a
 * mark for each kind of predictor, and a dashed line at the share asked about.
 *
 * Marks and not bars, because half right is where the axis can start and not
 * zero. The three kinds differ in shape as well as in shade.
 *
 * @param {Array<[string, number[]]>} groups  the distance, and a percentage for each kind
 * @param {string[]} kinds
 * @param {number} asked  the percentage the article asks about
 * @param {number} least  the lowest percentage tried, which stands for all below it
 */
export function neededChart({ groups, kinds, asked, least, width = 900 }) {
  const every = groups.flatMap(([, values]) => values);
  return marksByRow({
    groups, kinds, width, line: asked,
    written: (value) => (value <= least ? `\u2264${least}%` : `${value}%`),
    // Beside the mark where the dashed line would run through the figure.
    place: (value) => ({ position: value === asked ? "right" : "top" }),
    axis: numberAxis({
      format: (value) => `${value}%`, min: least - 5, max: Math.ceil(Math.max(asked, ...every) / 5) * 5 + 5,
    }),
  });
}

/** A multiple as it is read: two decimals below one, where 0.1 is a lot. */
export const times = (value) => value.toFixed(value < 1 ? 2 : 1);

/**
 * The money of the best of so many tries, for each 1 that holding ends with:
 * one row for each number of tries, and a dashed line where the two are equal.
 *
 * On a log axis, so that half as much is as far from the line as twice as much.
 *
 * @param {Array<[string, number[]]>} groups  the tries, and a multiple for each kind
 * @param {string[]} kinds
 */
export function triesChart({ groups, kinds, width = 900 }) {
  const every = groups.flatMap(([, values]) => values);
  const power = (value, round) => 10 ** round(Math.log10(value));
  return marksByRow({
    groups, kinds, width, line: 1,
    written: (value) => `${times(value)}\u00d7`,
    // One kind below its marks and one above, since two marks of a row can be
    // closer than their figures are wide. Near the line a figure starts or ends
    // at its mark, and so stays on its own side.
    place: (value, index) => ({
      position: index === 0 ? "bottom" : "top",
      ...(value > 0.6 && value < 1.6 ? { align: value > 1 ? "left" : "right" } : {}),
    }),
    axis: {
      ...numberAxis({
        format: (value) => `${value}\u00d7`,
        min: Math.min(0.1, power(Math.min(...every), Math.floor)),
        max: Math.max(10, power(Math.max(...every), Math.ceil)),
      }),
      type: "log",
    },
  });
}

/**
 * How often a day was large after each call of a rule: one row for each sort of
 * day, and a dashed line at half of the days.
 *
 * @param {Array<[string, number[]]>} groups  the days, and a percentage for each call
 * @param {string[]} kinds
 */
export function callsChart({ groups, kinds, width = 900 }) {
  const every = groups.flatMap(([, values]) => values);
  return marksByRow({
    groups, kinds, width, line: 50,
    written: (value) => `${Math.round(value)}%`,
    // Near the line a figure starts or ends at its mark, and so stays on its own side.
    place: (value) => ({
      position: "top", ...(Math.abs(value - 50) < 6 ? { align: value > 50 ? "left" : "right" } : {}),
    }),
    axis: numberAxis({
      format: (value) => `${value}%`,
      min: Math.max(0, Math.floor(Math.min(40, ...every) / 10) * 10),
      max: Math.min(100, Math.ceil(Math.max(60, ...every) / 10) * 10 + 10),
    }),
  });
}

/**
 * What a day of the one says about the next day of the other, both ways round
 * and beside the same day: one row for each measure of the chain.
 *
 * The marks carry no figures: three of them often stand on each other, and the
 * sentence under the figure has them all. It also draws how strongly each measure
 * feels a force, which is the same picture: a few marks from -1 to 1 in a row.
 *
 * @param {Array<[string, number[]]>} groups
 * @param {number} size  from where a relation matters, in either direction
 */
export function nextDayChart({ groups, kinds, size, width = 900 }) {
  const furthest = Math.max(size, ...groups.flatMap(([, values]) => values.map(Math.abs)));
  // One tenth more than the furthest mark needs, and the same on both sides.
  const end = (Math.floor(furthest * 10) + 1) / 10;
  return marksByRow({
    groups, kinds, width, line: [-size, size],
    written: agreed, place: () => ({ show: false }),
    axis: numberAxis({
      format: (value) => `${Number(value.toFixed(1))}`.replace("-", "\u2212"), min: -end, max: end,
    }),
  });
}

/** A gain as it is read: percent with one decimal, and never a minus zero. */
export function gained(share) {
  const value = Number((share * 100).toFixed(1));
  return `${value < 0 ? "\u2212" : ""}${Math.abs(value).toFixed(1)}%`;
}

/**
 * How much smaller an error gets, one row for each thing that was added: a mark
 * for the gain and a line for its range.
 *
 * The marks carry no figures, because the line would run through them; the
 * sentence under the figure has them all.
 *
 * @param {Array<[string, [number, number, number]]>} groups  low, gain, high
 * @param {number} size  from where a gain matters
 */
export function gainsChart({ groups, size, width = 900 }) {
  const ends = groups.flatMap(([, [low, , high]]) => [low, high]);
  const line = { silent: true, symbol: "none", label: { show: false } };
  const option = marksByRow({
    groups: groups.map(([name, [, gain]]) => [name, [gain]]),
    kinds: ["gain"], width, line: size, written: gained, place: () => ({ show: false }),
    axis: numberAxis({
      format: (value) => `${value < 0 ? "\u2212" : ""}${Math.abs(Math.round(value * 100))}%`,
      min: Math.floor(Math.min(0, ...ends) * 100) / 100,
      max: Math.ceil(Math.max(size, ...ends) * 100) / 100,
    }),
  });
  option.xAxis.interval = 0.01;
  // A plain line: the default draws a dot that a range does not have.
  option.legend.data = [{ name: "gain" }, { name: "range", icon: "path://M0,0h24v3h-24z" }];
  option.series.push(...groups.map(([name, [low, , high]], index) => ({
    // One name for them all, so that the legend has one entry.
    name: "range", type: "line", symbol: "none", silent: true, z: 1,
    data: [[low, name], [high, name]],
    itemStyle: { color: token("--accent") },
    lineStyle: { color: token("--accent"), width: 3 },
    ...(index === 0 ? {
      markLine: {
        ...line, lineStyle: { color: token("--muted"), type: "solid", width: 1.5 },
        data: [{ xAxis: 0 }],
      },
    } : {}),
  })));
  return option;
}

export const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** A difference with its sign, and a minus that is as wide as the plus. */
export const signed = (value) => {
  const whole = Math.round(value);
  return whole === 0 ? "0" : `${whole > 0 ? "+" : "\u2212"}${Math.abs(whole)}`;
};

/**
 * The seven days of each measure against their week, with the weekend in the
 * darker colour.
 *
 * @param {Array<[string, number[]]>} groups  the measure, and a percentage above
 *   or below the week's average for each day, Monday first
 */
export function weekdaysChart({ groups, width = 900 }) {
  const narrow = width < 480;
  return smallBars({
    groups, width, step: 20, names: WEEKDAYS.map((day) => (narrow ? day[0] : day)),
    strong: (_, day) => day >= 5, written: signed,
  });
}

/** An agreement as it is read, with a minus as wide as a digit. */
export const agreed = (value) => value.toFixed(2).replace("-", "\u2212").replace("\u22120.00", "0.00");

/**
 * The average storm: how strong the days are before and after its peak.
 *
 * @param {number[]} values  one for each day, the peak in the middle
 * @param {number} ordinary  the strength of an ordinary day, as a dashed line
 */
export function stormChart({ values, ordinary, width = 900 }) {
  const side = (values.length - 1) / 2;
  const signedDay = (day) => (day > 0 ? `+${day}` : String(day).replace("-", "\u2212"));
  return {
    ...frame(),
    tooltip: {
      ...frame().tooltip,
      formatter: (params) => {
        const [day, value] = (Array.isArray(params) ? params[0] : params).value;
        return `day ${signedDay(day)}<br>${Math.round(value)}`;
      },
    },
    grid: { left: width < 480 ? 32 : 48, right: 16, top: 16, bottom: 40 },
    xAxis: { ...numberAxis({ format: signedDay, min: -side, max: side }), interval: 7 },
    yAxis: { ...valueAxis({ format: (value) => String(value) }), min: 0, max: 100, axisTick: { show: false } },
    dataZoom: [],
    series: [{
      name: "strength", type: "line", data: values.map((value, k) => [k - side, value]),
      symbol: "circle", symbolSize: width < 480 ? 4 : 6,
      lineStyle: { width: 2, color: token("--accent") },
      itemStyle: { color: token("--accent") },
      markLine: {
        silent: true, symbol: "none", label: { show: false },
        lineStyle: { width: 1, type: "dashed", color: token("--muted") },
        data: [{ yAxis: ordinary }],
      },
    }],
  };
}

/**
 * How many days had so many entries of news: a bar for each kind of day, side
 * by side, each with its own figure.
 *
 * @param {Array<[string, number[]]>} groups  how many entries, and the days of each kind
 * @param {string[]} kinds  two of them
 */
export function newsChart({ groups, kinds, width = 900 }) {
  const narrow = width < 480;
  const name = { nameLocation: "middle", nameTextStyle: { color: token("--muted"), fontSize: 12 } };
  return {
    ...frame(),
    tooltip: { show: false },
    grid: { left: 48, right: 16, top: 40, bottom: 48 },
    legend: {
      top: 0, data: kinds, selectedMode: false, textStyle: { color: token("--muted"), fontSize: 12 },
    },
    xAxis: {
      type: "category", data: groups.map(([many]) => many),
      name: "entries of news", nameGap: 28, ...name,
      axisTick: { show: false }, axisLine: { lineStyle: { color: token("--line") } },
      axisLabel: { color: token("--muted"), fontSize: 12 },
    },
    yAxis: { ...valueAxis({ format: (value) => String(value) }), name: "days", nameGap: 28, ...name, minInterval: 1 },
    dataZoom: [],
    series: kinds.map((kind, index) => ({
      name: kind, type: "bar", barGap: "10%", barCategoryGap: "25%",
      data: groups.map(([, days]) => days[index]),
      // Filled and hollow, as the candles are: the two stay apart in any light.
      itemStyle: { color: token(index === 0 ? "--accent" : "--panel"), borderColor: token("--accent"), borderWidth: 1.5 },
      label: { show: true, position: "top", color: token("--ink"), fontSize: narrow ? 11 : 13 },
    })),
  };
}

/**
 * Two lists of days on one line of time: a short upright line for each day, in
 * the row of its side, and a diamond on those that match one of the other side.
 *
 * @param {string} first  the first day that could be on a list
 * @param {string} last   and the last one
 * @param {number} near   how many days apart two of them still match
 * @param {{market: Array<[string, boolean]>, chain: Array<[string, boolean]>}} sides
 */
export function momentsChart({ first, last, near, sides, width = 900 }) {
  const narrow = width < 480;
  const rows = [["Market", sides.market], ["Chain", sides.chain]];
  const points = (kept) => rows.flatMap(([name, days]) =>
    days.filter(([, match]) => match || !kept).map(([day]) => [day, name]));
  const matching = `at most ${near} days from one of the other side`;
  return {
    ...frame(),
    tooltip: { ...frame().tooltip, trigger: "item", formatter: ({ value }) => `${value[1]}<br>${value[0]}` },
    grid: { left: narrow ? 56 : 72, right: 16, top: narrow ? 56 : 40, bottom: 28 },
    legend: {
      top: 0, orient: narrow ? "vertical" : "horizontal", left: narrow ? 0 : "center",
      data: [{ name: "strange moment", icon: "rect" }, matching], selectedMode: false,
      textStyle: { color: token("--muted"), fontSize: 12 },
    },
    xAxis: {
      type: "time", min: first, max: last, splitLine: { show: false },
      axisLine: { lineStyle: { color: token("--line") } },
      axisLabel: {
        color: token("--muted"), fontSize: 12, hideOverlap: true,
        // Nine whole years touch each other on a phone.
        ...(narrow ? { formatter: "\u2019{yy}" } : {}),
      },
    },
    yAxis: {
      type: "category", inverse: true, data: rows.map(([name]) => name),
      axisTick: { show: false }, axisLine: { show: false },
      splitLine: { show: true, lineStyle: { color: token("--line") } },
      axisLabel: { color: token("--muted"), fontSize: 12 },
    },
    dataZoom: [],
    series: [
      {
        name: "strange moment", type: "scatter", symbol: "rect", symbolSize: [narrow ? 2 : 3, 44],
        data: points(false), itemStyle: { color: token("--accent") },
      },
      {
        name: matching, type: "scatter", symbol: "diamond", symbolSize: 14,
        data: points(true), itemStyle: { color: token("--ink") },
      },
    ],
  };
}

/**
 * How well each length agrees with the days that follow, for each property,
 * with the length in use in the darker colour.
 *
 * @param {number[]} lengths  in days
 * @param {Array<[string, number[], number]>} groups  the property, the agreement
 *   of each length, and the length in use
 */
export function agreementChart({ lengths, groups, width = 900 }) {
  const narrow = width < 480;
  const present = (group, bar) => lengths[bar] === groups[group][2];
  return smallBars({
    groups, width, step: 0.2, names: lengths.map(String), strong: present, written: agreed,
    // Seven figures of four characters do not fit side by side on a phone.
    figured: (group, bar) => !narrow || present(group, bar),
  });
}

/**
 * How many pairs are how alike, with the ones that are close in the darker
 * colour.
 *
 * @param {number[]} edges  of the bars, one more than there are bars
 * @param {number[]} counts  pairs in each
 * @param {number} close  the edge from which two are called close
 */
export function pairsChart({ edges, counts, close, width = 900 }) {
  const narrow = width < 480;
  return {
    ...frame(),
    tooltip: { show: false },
    grid: { left: 8, right: 8, top: 24, bottom: 48 },
    xAxis: {
      type: "category",
      // A phone has room for where each bar starts, and not for both its ends.
      data: counts.map((_, bar) => (narrow ? `${edges[bar]}` : `${edges[bar]}\u2013${edges[bar + 1]}`)),
      name: narrow ? "How alike, from" : "How alike two indicators are",
      nameLocation: "middle", nameGap: 32,
      nameTextStyle: { color: token("--muted"), fontSize: 13 },
      axisTick: { show: false },
      axisLine: { lineStyle: { color: token("--muted") } },
      axisLabel: { color: token("--muted"), fontSize: 12, interval: 0 },
    },
    // No numbers on the scale: the bars carry their own.
    yAxis: { type: "value", min: 0, show: false },
    dataZoom: [],
    series: [{
      name: "pairs", type: "bar", barWidth: "80%",
      data: counts.map((value, bar) => ({
        value, itemStyle: { color: token("--accent"), opacity: edges[bar] >= close ? 1 : 0.35 },
      })),
      label: {
        show: true, position: "top", color: token("--ink"), opacity: 1, fontSize: narrow ? 12 : 14,
      },
    }],
  };
}

/**
 * A small bar chart for each group, two by two and all on one scale.
 *
 * @param {number} step  what the ends of the scale are rounded out to
 * @param {(group: number, bar: number) => boolean} strong  which bars are darker
 * @param {(group: number, bar: number) => boolean} figured  which carry their figure
 */
function smallBars({ groups, names, step, strong, written, width, figured = () => true }) {
  const narrow = width < 480;
  const every = groups.flatMap(([, values]) => values);
  const min = Math.floor(Math.min(0, ...every) / step) * step;
  const max = Math.ceil(Math.max(0, ...every) / step) * step;
  const rows = Math.ceil(groups.length / 2);
  const side = (index) => index % 2;
  const down = (index) => Math.floor(index / 2);
  // What a title and the names under the bars need, whatever the rows are.
  const [above, below] = [18 / rows, 22 / rows];
  return {
    ...frame(),
    tooltip: { show: false },
    title: groups.map(([name], index) => ({
      text: name, left: side(index) ? "52%" : 0, top: `${(100 * down(index)) / rows}%`,
      padding: 0, textStyle: { color: token("--ink"), fontSize: 14, fontWeight: 600 },
    })),
    grid: groups.map((_, index) => ({
      left: side(index) ? "52%" : 0, width: "48%",
      top: `${(100 * down(index)) / rows + above}%`, height: `${100 / rows - above - below}%`,
    })),
    xAxis: groups.map((_, index) => ({
      type: "category", gridIndex: index, data: names,
      axisTick: { show: false },
      // The names stand under the chart and the line at zero.
      axisLine: { onZero: true, lineStyle: { color: token("--muted") } },
      axisLabel: { color: token("--muted"), fontSize: narrow ? 11 : 12, interval: 0, margin: 14 },
    })),
    // No numbers on the scale: the bars carry their own.
    yAxis: groups.map((_, index) => ({ type: "value", gridIndex: index, min, max, show: false })),
    dataZoom: [],
    series: groups.map(([name, values], index) => ({
      name, type: "bar", xAxisIndex: index, yAxisIndex: index, barWidth: "70%",
      data: values.map((value, bar) => ({
        value,
        itemStyle: { color: token("--accent"), opacity: strong(index, bar) ? 1 : 0.35 },
        label: { show: figured(index, bar), position: value < 0 ? "bottom" : "top" },
      })),
      label: {
        show: true, color: token("--ink"), opacity: 1, fontSize: narrow ? 10 : 13, distance: 3,
        formatter: ({ value }) => written(value),
      },
    })),
  };
}

/**
 * Rows of marks, one mark for each kind, and a dashed line across them.
 *
 * @param {number|number[]} line  where it stands, or where each of several does
 * @param {(value: number, index: number) => object} place  where the figure of a
 *   mark stands, by its value and its kind
 */
function marksByRow({ groups, kinds, line, axis, written, place, width }) {
  const narrow = width < 480;
  const looks = [["circle", "--ink"], ["diamond", "--accent"], ["triangle", "--muted"]];
  return {
    ...frame(),
    tooltip: { show: false },
    grid: {
      left: Math.max(narrow ? 56 : 72, 16 + 7 * Math.max(...groups.map(([name]) => name.length))),
      right: 24, top: narrow ? 32 + 20 * kinds.length : 56, bottom: 28,
    },
    legend: {
      top: 0, data: kinds, orient: narrow ? "vertical" : "horizontal", left: narrow ? 0 : "center",
      textStyle: { color: token("--muted"), fontSize: 12 },
      inactiveColor: token("--line"),
    },
    xAxis: {
      ...axis,
      splitLine: { lineStyle: { color: token("--line") } },
    },
    yAxis: {
      type: "category", inverse: true, data: groups.map(([name]) => name),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: token("--line") } },
      axisLabel: { color: token("--muted"), fontSize: 12 },
    },
    dataZoom: [],
    series: kinds.map((kind, index) => ({
      name: kind, type: "scatter", symbol: looks[index][0], symbolSize: 14,
      data: groups.map(([name, values]) => ({
        value: [values[index], name],
        label: place(values[index], index),
      })),
      itemStyle: { color: token(looks[index][1]) },
      label: {
        show: true, color: token("--ink"), fontSize: narrow ? 12 : 14,
        formatter: ({ value }) => written(value[0]),
      },
      ...(index === 0 ? {
        markLine: {
          silent: true, symbol: "none",
          lineStyle: { color: token("--ink"), type: "dashed", width: 1.5 },
          label: { show: false },
          data: [line].flat().map((at) => ({ xAxis: at })),
        },
      } : {}),
    })),
  };
}

function barsUnderLine({ groups, line, width, bars, over, unit }) {
  const written = (value, digits) => `${decimals(digits).format(value * 100)}${unit}`;
  const narrow = width < 480;
  return {
    ...frame(),
    tooltip: { show: false },
    grid: { left: narrow ? 40 : 56, right: 16, top: 44, bottom: 28 },
    legend: {
      top: 0,
      data: [
        { name: bars, icon: "rect" },
        // Two dashes: the default draws a dot the line does not have.
        { name: over, icon: "path://M0,0h10v3h-10z M14,0h10v3h-10z" },
      ],
      textStyle: { color: token("--muted"), fontSize: 12 },
      inactiveColor: token("--line"),
    },
    xAxis: {
      type: "category", data: groups.map(([name]) => name),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: token("--line") } },
      axisLabel: { color: token("--muted"), fontSize: narrow ? 11 : 12, interval: 0 },
    },
    yAxis: { ...valueAxis({ format: (value) => written(value, 1) }), min: 0 },
    dataZoom: [],
    series: [
      {
        name: bars, type: "bar", barWidth: narrow ? "80%" : "60%",
        data: groups.map(([, value]) => value),
        // Light, so that the line can be followed across the bars.
        itemStyle: { color: token("--accent"), opacity: 0.35 },
        // At the foot of the bar, away from the line.
        label: {
          show: true, position: "insideBottom", color: token("--ink"), opacity: 1,
          fontSize: narrow ? 11 : 14, formatter: ({ value }) => written(value, 1),
        },
      },
      {
        name: over, type: "line", data: line, symbol: "none", smooth: false,
        lineStyle: { width: 2, type: "dashed", color: token("--ink") },
        itemStyle: { color: token("--ink") },
      },
    ],
  };
}
