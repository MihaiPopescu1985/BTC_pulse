---
title: Has Bitcoin become calmer?
date: 2026-12-28
status: draft
summary: Bitcoin is known for wild days. We compared the size of an ordinary day's price change in nine years, with the rules for the answer written down first.
question: Is an ordinary day's price change smaller than it used to be?
answer: Undecided. Ordinary days look smaller than in 2018, but nine years are too few to be sure by the test we chose. A second check, using each day's high and low, does point to calmer.
data: 6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6
written: Claude Opus 5.6
---

Some days the price of Bitcoin hardly moves, and some days it moves a lot. People
call this [volatility](https://en.wikipedia.org/wiki/Volatility_(finance)).
**Is an ordinary day quieter now than it used to be?**

In short: it looks that way, but we cannot be sure. By the test we chose, the
answer is undecided.

"Calmer" here is only about the size of the moves. A price that falls a little
every day is calm too.

## How we checked

We took `#numbers.days count` days, from `#meta.first_day date` to
`#meta.last_day date`, and cut them into nine years of exactly 52 weeks. That way
each year has the same length and the same number of weekends.

- **A day's change** is how far the price moved from one day's close to the next,
  up or down. The close is the last price of the day, at midnight UTC.
- **An ordinary day** is the [median](https://en.wikipedia.org/wiki/Median) of a
  year: half of its days moved less than this, and half moved more. We did not use
  the average, because a few extreme days can pull it up.

Then we drew one [straight line](https://en.wikipedia.org/wiki/Linear_regression)
through the nine years and asked how much it falls or rises. The line is fitted to
the logarithms of the sizes, so that a halving counts the same wherever it starts.

The [rules for the answer](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/has-bitcoin-become-calmer/QUESTION.md)
were [written down and saved](https://en.wikipedia.org/wiki/Preregistration_(science))
before we compared the years.

```method
{"method": "sizes"}
```

```method
{"method": "times"}
```

## The answer: undecided

Ordinary days look smaller now than in 2018, but they did not shrink steadily. Each
bar is one year, and the dashed line is the one we fitted through them.

```chart
{"chart": "years"}
```

Along the line, an ordinary day became **`#numbers.change.less percent 0` smaller**
from the first year to the last. The range around that goes from
`#numbers.change.at_most percent 0` smaller to `#numbers.change.or_more percent 0`
*larger*. The range, a 95%
[confidence interval](https://en.wikipedia.org/wiki/Confidence_interval), shows
which values fit the data reasonably well.

"No change" is inside that range, so we cannot say yes. But the range also reaches
far below, so we cannot say that nothing changed. That is what undecided means here.

The uneven years are the reason. An ordinary day moved
`#numbers.years.2018.median percent 1` in 2018, and then
`#numbers.years.2021.median percent 1` in 2021, the wildest of the nine. In 2026 it
moved `#numbers.years.2026.median percent 1`.

```method
{"method": "answer"}
```

## The day's high and low say calmer

A day can jump, fall back, and close where it began. The close misses that. So we
did the same calculation with the distance between each day's highest and lowest
price.

This time days became `#numbers.range.less percent 0` smaller, with a range from
`#numbers.range.at_most percent 0` to `#numbers.range.at_least percent 0` smaller.
"No change" is outside. **By the same rules, this check alone would have said yes,
calmer.**

It does not change our answer. We decided beforehand that the close would count,
and this would be reported beside it. Picking the one with the clearer answer now
would be choosing the answer.

It is also not separate proof, because both use the same days. But it is a reason
to think that the calm may be real.

## How much this test can miss

Nine years are only nine points. To see what that means, we made up prices with
calm and wild stretches, and ran the same test on them
`#numbers.tried.tries count` times:

- **When ordinary days had really become half as large**, it noticed in only
  `#numbers.tried.halving percent 0` of the tries.
- **When nothing had changed**, it reported a change anyway in
  `#numbers.tried.nothing percent 0`.

So "undecided" is not a hidden "no". This test misses even a big change about half
the time.

```method
{"method": "tried"}
```

## Three more checks

**Wild days.** Days that moved about 5% or more went from
`#numbers.years.2018.wild_days count` in 2018 to
`#numbers.years.2026.wild_days count` in 2026. In 2021 there were
`#numbers.years.2021.wild_days count`.

**One year deciding everything.** We left out each year in turn. The result stayed
between `#numbers.without_one.least_less percent 0` and
`#numbers.without_one.most_less percent 0` smaller, so it does not depend on any
single year.

**Extreme days beside ordinary ones.** In each year, we compared a day near the
top, larger than 95% of the others, with an ordinary one. In 2018 it was
`#numbers.years.2018.shape 1` times as large, and in 2026
`#numbers.years.2026.shape 1` times. A calmer ordinary day does not mean that big
moves are gone.

```method
{"method": "by_year"}
```

## What this does not tell us

- **Why.** More trading, larger owners or quieter markets everywhere would all
  look the same here.
- **What comes next.** A calm year does not promise another one.
- **Whether Bitcoin is safe.** Calmer than before can still be wild. We did not
  compare it with anything else.
- **Anything before 2018.** Our prices begin in August 2017. We left out those
  first months because they are not a whole year. They are known as wild ones, so
  including them would probably have made the fall look bigger.
- **What we would have thought without looking.** We had already drawn how wild the
  price was over time, in [an earlier
  article](https://mihaipopescu1985.github.io/BTC_pulse/articles/are-daily-returns-random/).
  So this tests an impression we already had.

## How to check this

The prices are [one daily file](https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html#daily_price)
from one exchange, Binance, in USDT, a digital token that follows the US dollar.
These are [the exact files we used](https://github.com/MihaiPopescu1985/BTC_pulse/tree/6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6/datasets).

Every measured number here comes from
[`results.json`](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/has-bitcoin-become-calmer/results.json).
It was written by
[`analysis.py`](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/has-bitcoin-become-calmer/analysis.py),
and the folds above show parts of that file. You can also see [the price for the
same period](index.html?charts=price&from=2018-01-08&to=2026-12-27) on the
dashboard.
