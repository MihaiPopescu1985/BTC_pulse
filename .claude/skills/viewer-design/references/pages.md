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
- Chart panels are stacked full width, in a fixed order from the URL
  (`charts=`). The default order is price, on-chain amount, value bands.
- New charts follow `charts.md` and join the shared zoom group.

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

- A reading column of max 66ch. A figure stays in that column, framed as a
  panel: it is there to be read against the sentence beside it, and a chart
  wider than the text it belongs to is a chart the reader has to leave the
  paragraph for.
- A figure is written as a fenced `chart` block naming one of the dashboard's
  charts and a window; it is built by `plots.js`, like every other chart here.
  Under it, one `.sub` line gives the units and the period and links to the
  same window on the dashboard.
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
