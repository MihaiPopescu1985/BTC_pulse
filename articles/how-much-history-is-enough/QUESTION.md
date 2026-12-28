# How much history is enough?

**Written:** before the analysis

None of the gaps described below had been computed on the real prices when this
was written, on 2026-12-28. The price itself was not unseen, and this is what
was known:

- `are-daily-returns-random` had measured the same daily changes, all together.
  Large changes tend to follow large ones, for weeks.
- `has-bitcoin-become-calmer` had measured an ordinary day in each of nine
  years. They differ, and the later ones look calmer, though its answer was
  undecided. **So it was known that old days may describe a different Bitcoin**,
  which is a reason why more history might not always be better.
- The method was chosen by trying several on made-up prices. None was tried on
  the real ones.

## Question

How many days of past prices are needed to know what the next year's days will
be like?

"What the days are like" means the distribution of the daily changes: how many
days are small, how many are large, and in which direction. It does not mean
where the price will go.

## Data

`datasets/daily_price.json` at commit
`6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6`, field `close`. One market, BTCUSDT
on Binance. Days are UTC days. The first change is that of **2017-08-18**, and
the last day used is **2026-12-27**.

## Method

**A day's change** is `ln(close / close of the day before)` (`numpy.log`,
`numpy.diff`), with its sign.

**The gap** says how badly some history describes the year after it. Take any
size of change, and compare the share of days below it in the history with the
share of days below it in the following 364 days. The gap is the largest such
difference, over all sizes: `scipy.stats.ks_2samp(...).statistic`. A gap of 10
points means that somewhere, 10 days in 100 are on the wrong side. Only the
statistic is used; its p-value assumes days that do not depend on each other,
and these do.

**The lengths** are seven: the last 7, 28, 91, 182, 364 and 728 days, and
everything since the first day.

**The starting days** are 78, every 28 days from **2020-02-03** to
**2025-12-29**. On each, every length is measured against the same following 364
days. The first has 899 days behind it, so every length fits, and the last
year ends on the last day used. No history contains a day it is compared with.

**The main figure** for a length is its mean gap over the 78 starting days
(`numpy.mean`).

**Enough** is the shortest length for which no longer one has a mean gap more
than 2 points smaller. After it, more history helps by 2 points at most.

**Does one stretch decide it?** The 78 starting days are cut into six groups of
13, in order. Everything is repeated six times, leaving out one group each time.
A year that follows one group overlaps the next, so this is a check and not six
separate pieces of evidence.

Three things are reported beside the answer and do not decide it:

- **Does old history hurt?** The mean gap of everything, minus the smallest mean
  gap. Above 2 points, the article says that old days made the picture worse.
- **The bad day.** For each length of 91 days or more, the change that 5% of its
  days were below (`numpy.quantile`), and the share of the following 364 days
  below it. Good history gives about 5%.
- **The picture as it grows.** The distribution of the first 7, 91 and 364 days
  and of all days, beside each other. The longer ones contain the shorter ones,
  so they are bound to look more alike, and this proves nothing. It shows
  what a week looks like.

## What this method can see

Tried on made-up prices, 1,000 times for each kind. A gap never reaches zero: even
when nothing changes, two samples differ by luck, and everything had a mean gap
of about 5 points.

| Made-up prices | Enough, on average | Answer was a length | That length was right | Right or one step away |
|---|---|---|---|---|
| Nothing changes | 364 days | 100 of 100 | 88 | 100 |
| Wild stretches that half fade in two months | 364 days | 76 | 40 | 96 |
| Wild stretches that half fade in a year | 182 days | 42 | 41 | 78 |

The last two columns count only the tries that gave a length, out of 100 of
them. "Right" is the length the same rule gives for the average of all tries.

So the answer is a rough one: a length, give or take one step. Where wild
stretches last long, "undecided" came in 40 of 100 tries and "no length" in 18.
Letting the days also become half as large over the whole period gave a length in
60 and 39 of 100 tries for the two kinds of stretches, and it was right or one
step away in 98 and 78 of 100 of those.

Comparing with the next 91 days was tried too. So short a stretch has a larger
gap by luck, which hides the differences between the lengths, so it was not
used.

## What would count as an answer

Read from the top; the first line that fits is the answer, and one always does.
"All seven" are the full calculation and the six that leave a group out.

| | Result | Answer |
|---|---|---|
| 1 | The smallest mean gap is above 10 points in all seven | **No length is enough**: the past describes the next year badly |
| 2 | It is above 10 points in some of the seven, or leaving a group out moves "enough" by more than one step | **Undecided** |
| 3 | "Enough" is everything | **There is not enough yet**: each longer history still helped |
| 4 | Anything else | **About that length** |

A step is one place in the list of seven lengths.

The 2 points and the 10 points are judgements. Two is a difference few readers
would notice, and ten is 1 day in 10 on the wrong side, about twice the luck
alone. The mean gaps of all seven lengths are published, so that a reader who
prefers other limits can apply them.

## What no result here can show

- **Where the price will go.** Knowing how large the days are says nothing about
  their order.
- **The worst day.** The gap is about how many days fall where, and one
  terrible day in a year moves it by less than a third of a point.
- **What is enough for something else.** The next week, or another market, may
  need another length.
- **The years before August 2017.** They are not in the data.
- **That the next years will be like these.** Six years of starting days hold
  only a few different kinds of market.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-28, as written above.

Three things were added that decide nothing:

- The mean gaps of each group of starting days alone, beside the ones that leave
  it out.
- After the result was known, what "enough" would be with a limit of 1 point and
  of 3 points instead of 2.
- The check on made-up prices is part of `analysis.py`, so that a reader can run
  it: `python analysis.py tried`. It makes fewer tries than the table above, so
  its shares differ by a few in 100.

Two more were added on the same day, after a review of the article. They decide
nothing either:

- The mean gaps on made-up prices whose wild stretches half fade in two months,
  beside the ones where luck alone is at work.
- The bad day of each whole year, to see which years made the full history
  gloomy.

The review also found that the text had left out three things the results already
showed: the rule gives 364 days even when nothing changes, no group of starting
days alone gives 364 days, and for the starting days of 2025 old history did
hurt. The article now says all three.
