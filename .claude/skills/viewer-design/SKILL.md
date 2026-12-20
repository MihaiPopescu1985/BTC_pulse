---
name: viewer-design
description: Visual design rules for everything under viewer/ in BTC_pulse (dashboard, analysis pages, articles, charts). Use before writing or changing any page, CSS, chart option or colour in the viewer, and before adding a new chart or a new page type.
---

# Viewer design: direction B, "Report"

The viewer looks like a clean, disciplined report: light grey page, white panels,
one bold key figure on a yellow slab, sober slate charts. Chosen on 2026-12-13
from three mockups (see ROADMAP.md, step 0.3). `references/direction-b.png` shows
the approved look. When unsure, match it.

The point of the look is trust: a reader must be able to check every number in an
article against a chart. So the design stays quiet and lets the data be the only
thing that moves.

## Reference files

| File | Read it when |
|---|---|
| `references/tokens.md` | writing any CSS: colours, type, spacing, radii, dark mode |
| `references/charts.md` | adding or changing any chart (ECharts options, axes, zoom, colours) |
| `references/pages.md` | adding a page or section: dashboard, analysis page, article |
| `references/direction-b.png` | you want to see what "right" looks like |

## Non-negotiables

1. **One yellow slab per screen.** `#ffd84a` marks the single most important
   figure. It is never a chart colour, a button colour or a decoration. A second
   "important" figure is a normal panel.
2. **Colours come from the tokens only.** No hex values in components or chart
   code. Charts read the tokens at runtime (see `charts.md`).
3. **One typeface: Manrope**, self-hosted under `viewer/vendor/fonts/` (OFL), as
   ECharts is vendored at `viewer/lib/`. No font CDN. Numbers use `font-variant-numeric: tabular-nums`.
4. **One y-axis per chart.** Two measures means two charts on a shared time axis
   with synced zoom, never a dual axis.
5. **Every time-series chart on a dashboard or analysis page shares the same x
   range** and zooms together (`echarts.connect`). The URL holds that range.
   A figure inside an article is the exception and does not zoom at all: its
   period belongs to the sentence beside it, and it links to the dashboard,
   where moving the period is the point. So it must show the whole of what its
   caption names -- and if the data will not fit one view, the answer is
   aggregating it, splitting it in two or encoding it differently, never a
   scrollbar. A caption that has stopped being true is worse than a chart that
   is hard to read.
   Hover may enrich a figure and may never be the only place a fact appears:
   an article's page is also read by people and machines that never hover, and
   a number only a tooltip holds is a number this project has not published.
6. **No smoothing, no 3D, no gradients, no shadows, no emoji, no animation**
   beyond ECharts' own hover. Raw daily data is what we publish.
7. **Units in every chart subtitle**: what is summed, per what period, which
   timezone (UTC) and which scale ("log scale"). A chart drawing the day that
   is still running says that too.
8. **The day in progress is drawn, and never counted.** A dashboard whose
   newest point is yesterday reads as one nobody is keeping. It is shaded over
   the column its point sits in, so it cannot be mistaken for a finished day,
   and the rows a window, an average or a comparison is made of still end on
   the last day that is over.
9. **Works at 400px wide** and in dark mode. Check both before handing over.
10. **Touch targets are at least 44px** high (buttons, presets, Copy).
11. **Text is never coloured by series.** Labels, values and legends use the ink
    and muted tokens. Colour lives in the marks.

## Before you hand over a viewer change

- Open the page at 1280px and 400px, light and dark. Look for overflow,
  overlapping labels and legends sitting on the plot.
- Zoom one chart: do all charts follow, and do the y-axes rescale?
- Check that the day still running is drawn apart from the days that finished
  -- shaded, said in the subtitle -- and that nothing is computed from it.
- Check that no hex colour was added outside the tokens.
- Write the commit message. One functionality per commit, as AGENTS.md says.
