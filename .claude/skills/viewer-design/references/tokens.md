# Tokens

All colours are CSS custom properties on `:root`, written with `light-dark()` so
one declaration serves both modes. Components use only these names.

```css
:root {
  color-scheme: light dark;

  /* surfaces */
  --bg:     light-dark(#f6f7f9, #101418);  /* page */
  --panel:  light-dark(#ffffff, #171c22);  /* cards, chart panels, inputs */
  --line:   light-dark(#e3e6ea, #262d35);  /* borders, grid lines */

  /* text */
  --ink:    light-dark(#101418, #eef1f4);  /* headings, values, data lines */
  --muted:  light-dark(#58616c, #9aa4ae);  /* subtitles, axis labels, notes */

  /* emphasis */
  --accent: light-dark(#2d4a63, #9cc3e6);  /* primary series, selected control, focus ring */
  --slab:     #ffd84a;                     /* the ONE key figure; same in both modes */
  --slab-ink: #101418;                     /* text on the slab; same in both modes */

  /* sequential ramp for ordered categories (value bands etc.) */
  --ramp-lo: light-dark(#c4d3df, #24384a);
  --ramp-hi: light-dark(#22394d, #bcd8f0);

  /* type */
  --font: "Manrope", system-ui, sans-serif;
}
:root[data-theme="light"] { color-scheme: light; }
:root[data-theme="dark"]  { color-scheme: dark; }
```

`data-theme` on `<html>` forces a mode; without it the system setting decides.

## Contrast (checked 2026-12-13, WCAG ratio)

| Pair | Light | Dark |
|---|---|---|
| ink on bg | 17.3 | 16.3 |
| muted on panel | 6.3 | 6.8 |
| accent on panel | 9.3 | 9.3 |
| slab-ink on slab | 13.4 | 13.4 |

All text pairs pass AA (4.5). If you change a token, recompute and update this table.
`--line` and `--ramp-lo` are deliberately faint (about 1.3–1.5 against the panel).
They are never used for text or for the only cue of anything.

## Type

| Use | Size / weight |
|---|---|
| Page title (h1) | `clamp(32px, 5vw, 48px)` / 700, line-height 1.05 |
| Key figure | `clamp(26px, 3.4vw, 36px)` / 700, tabular-nums |
| Panel / chart title (h2) | 18px / 600 |
| Body | 16px / 400, line-height 1.55 |
| Article body (inside `.column`) | 20px / 400, line-height 1.7 — the page is the column, so the type carries the line length |
| Subtitles, notes, axis labels | 14px (axis 12px) / 400, `--muted` |

Body text is never below 14px. Article reading width is at most 66ch.

## Spacing and shape

- Spacing scale: 4, 8, 12, 16, 24, 48px. Panels have 16px padding. The gap between panels is 16px.
- Page: `max-width: 1240px`, side padding `max(16px, 3vw)`.
- Radii: panels and key-figure cards 12px, controls 8px.
- Borders are 1px in `--line`. No shadows.
- The key-figure row is a grid: `repeat(auto-fit, minmax(min(100%, 220px), 1fr))`.

## States

- Selected control: border in `--accent` plus `inset 0 0 0 1px var(--accent)`.
- Focus: `outline: 3px solid var(--accent); outline-offset: 2px` on `:focus-visible`.
- Respect `prefers-reduced-motion`. There is no motion to reduce today, so keep it that way.
