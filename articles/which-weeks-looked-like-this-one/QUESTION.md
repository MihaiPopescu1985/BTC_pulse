# Which earlier weeks looked like this one, and what happened next?

**Written:** reconstructed afterwards

Written from code that already existed, in December 2026, and it describes what
that code does rather than what it was meant to do. Nothing here was decided in
advance of looking.

The code is in `archive/` and, unlike the other migrated drafts, **it runs.**

## Question

Take a stretch of days -- five, say -- and describe each of its candles by shape
rather than by price. Which earlier stretches in the history were most alike,
and what did the days after those stretches do?

The tool's own documentation is firm about what this is not: "NOT prediction.
This is statistical analog search." That distinction is the honest part of it,
and most of what follows is about how much weight the word *statistical* can
carry here.

**The question is open until a window is pinned.** The query stretch arrives on
the command line, so there is no article yet -- only the machinery for one. A
published version has to choose its window and say why that one.

## Data

`datasets/daily_price.json` directly, with `--input-fmt json`. No project code,
no feature table, nothing deleted: `timestamp`, `open`, `high`, `low` and
`close` are the whole input, and the first step derives its own candle geometry
from them. This is the only piece of the old work that was ever one step from
published data.

No dataset commit is pinned. The tool reads the file it is given.

Imports: `numpy`, `pandas`, `matplotlib`.

## Method

**Two steps.** `candles_btc_features.py` turns the prices into a table of candle
features and forward outcomes. `candlestick_research_tool_v4.py` reads that
table, takes a query window, and ranks every other window by how close it is.

**Each candle becomes eight numbers**: the range, the net move and the two
shadows as percentages of the previous close; the upper shadow, lower shadow
and body as fractions of the range; and the direction as a sign. A window of
*L* days is those eight numbers concatenated, so a five-day window is a point
in forty dimensions. With `--standardize` each component is z-scored first, so
no component dominates by being measured in larger units.

**Distance** is Euclidean, cosine, or Mahalanobis with the covariance from
`numpy.cov`. Windows within ten days of the query are excluded, so a match
cannot be the query overlapping itself.

**Similarity is a transform of distance**, not a measure of its own:

    similarity = exp(-distance / tau)

and `tau` is the median -- or the 75th percentile -- **of this query's own
candidate distances**. See below: this is the thing most likely to be
misread.

**Outcomes** are attached at the end of each matched window, from the forward
log-returns and the maximum favourable and adverse excursions the first step
computed.

**No statistic is written by hand.** The covariance is `numpy.cov`, the
distances are numpy, the kernel is an exponential. Nothing is fitted, so there
is nothing to leak.

**What it writes:** `interval_matches.csv`, a `meta.json` recording every
parameter and the `tau` it chose, and an HTML report with the charts embedded
as images. The two steps together are deterministic: the same input gives the
same bytes, the report included.

**How it was run**, from `strategies/README.md`, which this note replaces:

    python candles_btc_features.py --input ../datasets/daily_price.json \
      --input-fmt json --output out.csv
    python candlestick_research_tool_v4.py --input out.csv --key-col timestamp \
      --start 2026-11-18 --end 2026-11-22 --standardize --metric euclidean \
      --min-sim 0.50 --out-dir research_out_v4

`--key-col` is `timestamp` because that is what the published price records call
the day, and the first step carries the name through. `--start` and `--end`
must fall inside the range the feature table covers.

## What would count as an answer

Not recorded, and nothing in the code computes it. The documentation offers a
decision flow instead -- enough matches, positive outcome skew, favourable
excursion larger than adverse, "then strong historical bias" -- with no test
behind any of the three.

Reconstructing what an answer would have to be: the forward outcomes of the
matched windows would have to differ from the forward outcomes of *all*
windows by more than selection alone explains. Ranking 3,381 candidates and
reading the best of them is a selection procedure, and the selected tail of a
pure noise series also has a distinctive-looking outcome distribution. So the
comparison is against the base rate, with the number of comparisons accounted
for, and nothing here does that.

## Changes to the method after looking

Not recorded.

## Where it stands

**It runs, it is deterministic, and its central number does not mean what it
appears to mean.**

- **`min-sim 0.50` is not a fixed bar.** Because `tau` is the median of this
  query's candidate distances, `similarity >= 0.50` is the same as `distance <=
  0.69 * median distance for this query`. A quiet week and a violent week are
  each judged against their own spread, so the threshold moves with the
  question. The cheat sheet's table -- above 0.70 a near clone, 0.50 to 0.70 a
  strong analog -- reads as absolute and is not. A run on 2026-11-18 to
  2026-11-22 returned 32 matches out of 3,381 candidates at `tau = 8.05`; the
  same threshold on another week can return none, and that is an answer about
  rarity rather than a fault to be tuned away.
- **`past_only` is off by default.** Nothing stops a window from *after* the
  query being offered as a precedent for it, and the outcomes attached to such
  a match are days after the query too. For a query at the end of the series
  that is harmless. For a query anywhere else it is the analog set reading the
  future, and the flag that prevents it has to be asked for.
- **"Statistical confidence" is the documentation's word, not the code's.**
  There is no test anywhere: no base rate, no account of how many windows were
  scanned, no interval on any outcome. Match count is offered as confidence,
  and match count is mostly a statement about `tau`.

**The first job for whoever picks this up**, in order:

1. Pin a window and a dataset commit, and say why that window. Without this
   there is no article, only a tool.
2. Compute the baseline: the same forward outcomes over all windows, so the
   matched ones have something to be different from.
3. Turn `past_only` on, or justify leaving it off for the chosen window.
4. Report `tau` beside every similarity, or convert the threshold into
   something absolute, so a number quoted in prose keeps its meaning.
