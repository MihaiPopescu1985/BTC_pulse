# Has Bitcoin become calmer?

**Written:** before the analysis

The yearly figures below had not been computed when this was written, on
2026-12-28. The price itself was not unseen, and this is what was known:

- `are-daily-returns-random` had measured the same daily changes from August
  2017 to 2026-12-13, all together. It also drew their 30-day volatility over
  the whole period. Its wildest month ended on 2020-04-06 and its calmest on
  2023-08-13, the later of the two. **So anybody who has read that article has
  an impression of the answer**, and this is a test of that impression, not a
  blind one.
- That late 2017 was a wild time for the price is common knowledge.
- The method was chosen by trying several on made-up prices. None was tried on
  the real ones.

## Question

Is an ordinary day's price change smaller than it used to be?

"Calmer" is about the size of the changes and not their direction. A price that
falls a little every day is calm.

## Data

`datasets/daily_price.json` at commit
`6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6`: fields `close`, and `high` and `low`
for one of the checks. One market, BTCUSDT on Binance. Days are UTC days.

**From Monday 2018-01-08 to Sunday 2026-12-27**: nine periods of 364 days, which
is 52 whole weeks each. Last day used: **2026-12-27**. The close of 2018-01-07
is read too, because the first change needs it.

The periods are called years here, and each begins within ten days of a 1
January. They are counted back from the last complete Sunday, so that all have
the same length and the same number of each day of the week.

That leaves out the first months of the dataset, August 2017 to early January
2018. They are not a whole year, and they were wild, so leaving them out makes
"calmer" harder to find and not easier.

## Method

**A day's change** is `ln(close / close of the day before)` (`numpy.log`,
`numpy.diff`), and its size is that without the sign (`numpy.abs`).

**An ordinary day** is the median size in a year (`numpy.median`): half of the
days moved less than this. The median, because a few extreme days can decide a
standard deviation, and this question is about the other days.

**The main figure** is how many times larger or smaller an ordinary day became
from the first year to the ninth. A straight line is fitted through the
logarithms of the nine medians, against the year's number:
`statsmodels.api.OLS(...).fit()`. With `slope` the change per year, the figure
is `exp(8 * slope)`. One is no change, 0.5 is half as large.

**Its range** is the 95% interval of the slope, `conf_int()`, put through the
same formula.

Four things are reported beside the answer and do not decide it:

- **The day's range.** The same figure from `ln(high / low)`. A day can travel
  far and close where it began, and only this sees it.
- **Wild days.** For each year, how many days had a change of size 0.05 or more,
  which is about 5%.
- **The shape.** For each year, the size that 95% of the days stayed under
  (`numpy.quantile`) divided by the median. If ordinary days and extreme days
  shrank together, this stays the same. If it grows, the calm is interrupted by
  days that are more extreme beside it.
- **Does one year decide it?** The main figure again, nine times, leaving out one
  year each time. The smallest and the largest are reported.

## What this method can see

Tried on made-up prices with wild and calm stretches that come and go:

- **When nothing had changed**, it reported a change in about 6 or 7 of 100
  tries if a stretch half fades within one or two months, about 15 if it takes
  half a year, and about 25 if it takes a year.
- **When days had really become half as large**, it noticed in about 48 of 100,
  with stretches that half fade in two months.

So it misses even a halving about as often as it finds one. Nine years are few,
and "undecided" is a likely answer. Dividing the same years into quarters or
weeks found more, and also reported changes that were not there up to four times
as often, so it was not used.

## What would count as an answer

Read from the top; the first line that fits is the answer, and one always does.
*F* is the main figure.

| | Result | Answer |
|---|---|---|
| 1 | The whole range is below 1, and *F* is 0.8 or less | **Yes**, calmer |
| 2 | The whole range is above 1, and *F* is 1.25 or more | **No**, wilder |
| 3 | The range leaves out 1, and *F* is between 0.8 and 1.25 | **It changed, but too little to matter** |
| 4 | The range contains 1, and all of it is between 0.8 and 1.25 | **No**, about the same |
| 5 | Anything else | **Undecided**: the range is too wide to say |

0.8 is a judgement about size: a fifth smaller. 1.25 is the same step in the
other direction. A range that ends at exactly 1 contains it.

If the day's range would give another answer by the same table, the article says
so beside the answer, and the answer stays.

## What no result here can show

- **Why.** More trading, larger owners and quieter markets everywhere would all
  look the same here.
- **What comes next.** A calm year does not promise another one.
- **Whether it is safe.** Calmer than before can still be wilder than almost
  anything else, and nothing else is measured here.
- **A path that is not a line.** Wild years in the middle, or a change that
  happened all at once, are described badly by one figure. The nine medians are
  published so that a reader can see the path.
- **Other markets.** This is one exchange, and a day's high or low can be set by
  a single trade on it.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-28, as written above.

One thing was added after the result was known, on the same day: the check on
made-up prices is now part of `analysis.py`, in `tried()`, so that a reader can
run it. It covers stretches that half fade in two months. It does not read the
real prices, and it decides nothing.

Three more things were added on the same day, after a review of the article:

- Leaving out one year each time now also records the range and the answer, and
  not only the figure. The figure alone had hidden that the answer changes when
  2021 is left out.
- The same is done for the day's range.
- The made-up prices are also tried with stretches that half fade in a year,
  where false alarms are more common.
