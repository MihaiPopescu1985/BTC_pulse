# Pages

All pages share one header, the tokens and the chart rules. They differ in what
leads.

## Page skeleton (all pages)

1. A **site header**: project name (links home), nav to Dashboard, Analyses and
   Articles, and a theme toggle. It is one row, and it wraps on phones.
2. An **h1** with one lede sentence below it in `--muted` (max 66ch). It says what
   the page shows and where the data comes from.
3. The content (below).
4. A **footer note** with the data source, the last complete day, and the dataset
   commit when the page is a snapshot.

## Dashboard

- A key-figure row of 3 cards. Exactly one card, the first, is on the slab.
  Each card has a label with its date, the figure, and one line of context
  computed from the data (for example "higher than 81% of the last 365 days").
- A control row: period presets, then the snapshot field and the Copy button.
  It stays in one row on desktop and wraps on phones.
- It is about today: the price is its one chart, and under it are the chance of
  a wide day and the earlier weeks that looked like this one. Every other
  series is in the explorer.
- A chart is added here only when it answers a question worth asking every day.
  It then follows `charts.md` and zooms together with the price.

## Analysis page (one question, several charts)

Same building blocks as the dashboard, with a narrower purpose:

- The h1 is the question ("Are daily returns random?").
- The key figure on the slab is the answer statistic (for example a test value
  with its p-value), with a plain-language line under it.
- Charts come in the order of the argument. Between panels, a short paragraph
  (max 66ch, not in a panel) says what to look at in the next chart.
- It ends with "Method" and "Reproduce" sections. Reproduce gives the snapshot
  link and the dataset commit.

## Article

- **The article fills the page, like the dashboard.** There is no reading
  column: moving between the dashboard and an article should not change how
  wide the site is. Everything below the header sits in one `.column` element,
  which carries the article's type scale rather than a width.
- **The type pays for the line length.** A full-width line runs about 105
  characters, which is past where the eye loses its place coming back to the
  left edge. Body text is 20px, not 16px, and the leading is 1.7, not 1.55 --
  the leading is what actually helps the return sweep. Headings and notes move
  up with it: h2 30px, h3 23px, notes and subtitles 16px.
- Never write the measure on the blocks inside the column. `ch` is resolved
  against the font size of the element it is written on, so one `66ch` is about
  560px on a paragraph and about 1700px on an h1. Width belongs to the column.
- A figure fills the column too, and is taller than a dashboard chart to match:
  `clamp(260px, 26vw, 380px)`, or `clamp(320px, 29vw, 420px)` with a legend.
  300px under a 1166px chart is a letterbox.
- A figure is written as a fenced `chart` block naming one of the dashboard's
  charts and a window; it is built by `plots.js`, like every other chart here.
  Under it, one `.sub` line gives the units and the period and links to the
  same window, on the dashboard for the price and in the explorer for the rest.
- The video embed (privacy-enhanced YouTube, 16:9, lazy) goes after the lede.
- Every number in the text that comes from data links to a snapshot that shows it.
  A `node --test` test checks the number (roadmap 1.6).
- Use no slab inside articles unless the article has one headline finding.
  Then that finding gets the slab, once.

## Rules that apply everywhere

- One h1 per page. Headings in order.
- Mark illustrative or partial content in text, never only with colour.
- No empty states without a reason. If data failed to load, say so and say
  what to try.
- The clipboard is written only from a click, with a fallback that selects the text.
