# Do indicators repeat each other?

**Written:** before the analysis

What was known on 2026-12-30:

- **A quick count from the day before.** Among the 56 price series the explorer
  then had, putting together those whose ranks correlate at 0.9 or more left 31
  groups. It was not kept as a result, and it did not say which.
- Some of the older series repeat each other by their formulas, whatever the
  prices are. `ROADMAP.md`, phase 13, has a first draft of what each one repeats.
- The twenty indicators below were chosen by their questions. No correlation
  between them had been measured.

## Question

A charting tool offers dozens of indicators. If several of them say the same
thing, a reader who sees them agree believes that there is more evidence than
there is. So: do any of ours repeat each other?

**It is never about the price that follows.** An indicator is not better or
worse here because of what the price did next.

It is asked twice:

1. **Of the twenty indicators** in "The questions" of phase 13. Each is meant to
   answer a question of its own. Does any of them repeat another?
2. **Of the 55 older series** the explorer still offers. Which of them repeat one
   of the twenty?

The 55, by what the draft in `ROADMAP.md` says about them:

| Draft | Series |
|---|---|
| Replaced by one with whole weeks | `relative_volume_20`, `ER_20`, `vol_20`, `switch_rate_50`, `ONCHAIN_WHALE_SHARE` |
| Repeat by their formula | `RVR_20`, `RVR_50`, `RVR_200`, `body_to_range_ratio`, `close_in_range`, `volume_log1p`, `ONCHAIN_AMOUNT_LOG`, `ONCHAIN_AMOUNT_TOTAL`, `ONCHAIN_TX_WHALE`, `ONCHAIN_TX_MID` |
| Repeat, nearly | `ewma_vol`, `parkinson_vol`, `garman_klass_vol`, `atr_pct`, `TS_20`, `TS_50`, `TS_200`, `LR_20`, `LR_50`, `LR_200`, `R_3`, `R_7`, `R_14`, `dist_from_mean_vol_units`, `ER_50`, `ER_200`, `run_magnitude_up`, `run_magnitude_down`, `ONCHAIN_DOMINANCE`, `ONCHAIN_TX_SMALL` |
| Part of another | `run_length_up`, `run_length_down`, `upside_semi_vol`, `downside_semi_vol` |
| Misleading | `candle_body`, `candle_range`, `true_range`, `atr`, `ONCHAIN_AMOUNT_PCT`, `ONCHAIN_WHALE_TX_PCT`, `ONCHAIN_DOM_PCT` |
| Compared with their own past already | `volume_z`, `ONCHAIN_VOL_Z`, `ONCHAIN_DOM_Z`, `ONCHAIN_WHALE_SHARE_Z` |
| No question of their own | `return_accel`, `band_w`, `band_pos`, `time_since_local_high`, `time_since_local_low` |

Data that is only drawn, such as the price and its averages, is not judged.

## Data

The six daily datasets of the site, at commit
`633704af066ea54edbbf883b66e349363d9a9450`: `daily_price.json`,
`daily_amounts.json`, `daily_tx_size.json`, `daily_fees.json`,
`daily_coins.json` and `daily_addresses.json`. Last day used: **2026-12-29**.

Everything is judged on **2,693 days, from 2019-08-16 to 2026-12-29**. The first
is the earliest day on which every one of the twenty can be compared with a year
of its own past. One older series, `volume_z`, needs two years before its first
value, and is judged on the 2,328 days from 2020-08-15.

## Method

**The series are computed again** from their formulas, with `numpy` and `pandas`,
and must equal the ones the explorer draws before anything is compared.

**Each value is compared with its own past**, as on the page: on what share of
the 365 days before was it lower? Equal values count half
(`scipy.stats.percentileofscore`, `kind="mean"`). This takes away the slow
growth. Two series that both grew over the years would look alike without having
anything to do with each other.

**How alike two series are** is the correlation between their shares
(`numpy.corrcoef`), without its sign: a series that is high whenever another is
low tells the same story. It is measured three times: on all the days, on the
first 1,346 and on the last 1,347. **The lowest of the three is the figure that
decides**, so two series must be alike in both halves.

| Lowest of the three | Called |
|---|---|
| 0.9 or more | **The same story** |
| 0.7 or more, and below 0.9 | **Close** |
| Below 0.7 | **Different** |

At 0.9, about four fifths of the movement of one is in the other; at 0.7, about
half. Both limits are a judgement, and they were set before looking.

**From several others together.** A series can repeat no single one and still say
nothing new, if two or three others give it. So each is also estimated from
several others at once, by a straight-line formula
(`sklearn.linear_model.LinearRegression`): one of the twenty from the other
nineteen, an older series from the twenty. The formula is found in one half of
the days and tried in the other, then the other way round. The lower of the two
scores (`sklearn.metrics.r2_score`) decides, and at **0.81** or more the series
**can be made from the others**. 0.81 is 0.9 times 0.9, the same limit.

**No p-values.** The question is how alike two series are and not whether they
are related at all. Most of them are: they are made from the same price.

## What would count as an answer

**For the twenty**, 190 pairs and twenty estimates:

| Result | Answer | What is done |
|---|---|---|
| At least one pair is the same story, or at least one indicator can be made from the others | **Yes**, some repeat | Each is named. The maintainer decides which one leaves the list, by which question is the plainer one, and not by the price |
| Neither, and at least one pair is close | **No, but some are close** | All stay. The article names the close pairs, so that nobody counts them as two separate pieces of evidence |
| Neither, and no pair is close | **No** | All stay |

**For the older series**, read from the top; the first line that fits is the
result of that series. It is compared with the twenty, and with four kinds of
data that are drawn as they are: the volume, the bitcoin moved in a day, and the
daily number of transactions in each of the two highest value bands.

| | Result | Called |
|---|---|---|
| 1 | The same story as one of those 24 | **Repeats** it |
| 2 | Can be made from the twenty | **Repeats** several together |
| 3 | Close to one of the 24 | **Close** to it |
| 4 | Anything else | **Something else** |

If it is the same as several, or close to several, the most alike is named. A
series that repeats leaves the explorer's list in step 13.5. One that is close,
or something else, is not kept for that reason: it still needs a question of its
own.

Where a result differs from the draft in `ROADMAP.md`, the article says so.

**Reported beside it, deciding nothing:**

- the correlation of the ranks of the values themselves, not compared with their
  past (`scipy.stats.spearmanr`);
- how much of `ONCHAIN_AMOUNT_PCT`, `ONCHAIN_WHALE_TX_PCT` and `ONCHAIN_DOM_PCT`,
  each compared with its own past, is only the day of the week (`rsquared` of
  `statsmodels.formula.api.ols`). They compare a day with the day before it, and
  weekends are quieter.

## What the rules do on made-up series

Tried before this was written, with no real data: 200 made-up sets.

- **Twenty series that have nothing to do with each other**, some as slow as a
  change over 200 days: no pair was ever called close or the same, and none
  could be made from the others.
- **Two series that are alike at a known level**, out of 100:

| Alike at | How slow | Different | Close | The same |
|---|---|---|---|---|
| 0.80 | 7 days | 0 | 100 | 0 |
| 0.80 | 200 days | 58 | 40 | 2 |
| 0.90 | 7 days | 0 | 96 | 4 |
| 0.90 | 200 days | 12 | 75 | 14 |
| 0.95 | 7 days | 0 | 0 | 100 |
| 0.95 | 200 days | 1 | 46 | 54 |
| 0.98 | 200 days | 0 | 3 | 97 |

So the rules do not find a likeness where there is none, and they **often call a
slow pair less alike than it is**. "Close", for two slow series, can be the same
story.

## What no result here can show

- **Whether any of them is useful**, or says anything about the price that
  follows.
- **A relation that is not a straight one.** A series that is high both after
  large rises and after large falls would be called different from the change of
  the price, although it follows from it.
- **A likeness that comes later.** Two series that tell the same story ten days
  apart are called different here.
- **That a likeness lasts.** Seven years hold few separate periods.
- **Indicators we do not have.** The older series are the ones this site offered,
  and not all that exist.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-30, as written above.

Every series was compared with the one the explorer draws, on every judged day,
and they agree to the ninth digit. For `upside_semi_vol` and `downside_semi_vol`
the last digits differ, and that turns a few equal values into unequal ones: the
share of the past year is then different by up to 0.55 points of 100. That check and
the trial on made-up series were run once, and are not part of `analysis.py`.

**After a review of the article, on the same day,** these were added. They decide
nothing, and the results above stay as they were.

- The falls' share looks back 21 days, and the change it is close to looks back 30.
  Compared with the change over the same 21 days it is 0.92, which would be the
  same story.
- How many older series would repeat with other limits.
- Which of the older series that do not repeat one of the 24 repeat each other.
- How many of the 35 that the draft said were replaced, or repeat, did not.
