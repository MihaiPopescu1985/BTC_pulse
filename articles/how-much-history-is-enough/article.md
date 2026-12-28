---
title: How much history is enough?
date: 2026-12-28
status: draft
summary: A week of prices says almost nothing about what Bitcoin's days are like. We compared seven lengths of history with the year that followed, with the rules for the answer written down first.
question: How many days of past prices are needed to know what the next year's days will be like?
answer: About one year. Longer histories described the following year only a little better, and no length described it perfectly. The answer is rough: half a year or two years are its neighbours.
data: 6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6
written: Claude Opus 5.6
---

People judge Bitcoin by its past: how much it moves on a normal day, and how bad a
bad day can be. **But how much of the past do you need to look at?** A week? A year?
Everything?

In short: about one year. A week says almost nothing. More than a year helps, but
only a little. And even all the history there is does not describe the next year
perfectly.

This is about what the days are like, not about where the price will go.

## What a week looks like

Take each day's change in price, up or down, from one day's close to the next. The
close is the last price of the day, at midnight UTC. Then sort the days by the size
of their change. The result is called a
[distribution](https://en.wikipedia.org/wiki/Frequency_(statistics)): it
shows which days are common and which are rare.

This is how the picture grows, starting from the first day in our data,
`#meta.first_day date`. The last column holds all
`#numbers.growing.everything.days count` days:

| Share of days that | 1 week | 13 weeks | 52 weeks | All |
|---|---|---|---|---|
| fell by about 5% or more | `#numbers.growing.7.fell_5_or_more percent 0` | `#numbers.growing.91.fell_5_or_more percent 0` | `#numbers.growing.364.fell_5_or_more percent 0` | `#numbers.growing.everything.fell_5_or_more percent 0` |
| moved less than about 0.5% | `#numbers.growing.7.about_the_same percent 0` | `#numbers.growing.91.about_the_same percent 0` | `#numbers.growing.364.about_the_same percent 0` | `#numbers.growing.everything.about_the_same percent 0` |
| rose by about 5% or more | `#numbers.growing.7.rose_5_or_more percent 0` | `#numbers.growing.91.rose_5_or_more percent 0` | `#numbers.growing.364.rose_5_or_more percent 0` | `#numbers.growing.everything.rose_5_or_more percent 0` |

The first week had no very bad day and no very quiet one. Somebody who saw only that
week would not know that either exists.

But this table cannot tell us when to stop. The last column contains all the others,
so the columns must become more alike as they grow. We need a fairer test.

```method
{"method": "growing"}
```

## A fairer test: the year that came next

We stood on `#numbers.starts.count` different days of the past, one every four weeks,
from `#numbers.starts.first date` to `#numbers.starts.last date`. On each one we looked
back over seven lengths of history: 1, 4, 13, 26, 52 and 104 weeks, and everything.
Then we compared each history with **the 52 weeks that came after**, which it had not
seen.

To compare them we used **the gap**. Pick any size of change, for example a fall of
2%. Count the share of days below it in the history, and in the year that followed.
The gap is the largest difference you can find this way, over all sizes. A gap of 10
points means that 10 days in 100 were on the wrong side. Statisticians call it the
[Kolmogorov–Smirnov statistic](https://en.wikipedia.org/wiki/Kolmogorov%E2%80%93Smirnov_test).
We chose it because it looks at the whole distribution and not only at the average.

**Enough** is the shortest history that no longer one beats by more than
`#numbers.limits.worth percent 0` of days, which is 2 points. That limit is our own
choice. The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/how-much-history-is-enough/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/15f96bc1795bc407fdfe07313592e26557da422e)
before we compared any lengths.

```method
{"method": "gap"}
```

```method
{"method": "gaps"}
```

```method
{"method": "enough"}
```

## The answer: about one year

The gap shrinks quickly at first, and then hardly at all. Each bar is the average gap
for one length of history, and lower is better.

```chart
{"chart": "lengths"}
```

The dashed line is luck. Even if Bitcoin never changed, two groups of days would
differ a little by chance, and small groups would differ more. We measured this on
made-up prices where nothing changes.

- **One week** had a gap of `#numbers.points.gaps.7 1` points. Luck alone leaves
  `#numbers.points.luck.7 1`, so nearly all of the gap comes from having only seven
  days.
- **52 weeks** had a gap of `#numbers.points.gaps.364 1` points. No longer history was
  better by more than `#numbers.points.more_helps_by 1` points, which is under our
  limit. **So 52 weeks is the answer.**
- **Everything** had the smallest gap, `#numbers.points.gaps.everything 1` points, but
  luck alone would leave only `#numbers.points.luck.everything 1`. The rest
  suggests that Bitcoin's days do change from year to year, and a longer history
  cannot remove that.

```method
{"method": "answer"}
```

```method
{"method": "luck"}
```

## How sure is "one year"?

It is a rough answer. We checked it in two ways.

**Leaving out part of the data.** We cut the starting days into six groups and left out
each one in turn. The answer stayed at 52 weeks `#numbers.without_one_enough.364 count`
times out of six. Once it became 26 weeks, and once 104 weeks. Our rules allowed a move of
one step like this. A bigger one would have made the answer "undecided".

**Another limit.** With a limit of 1 point instead of 2, the answer would be
`#numbers.other_limits.stricter` days, or two years. With 3 points it would be
`#numbers.other_limits.looser` days, or half a year. We added this check after seeing
the result. So "one year" depends on what you call a small difference.

Before using the method, we also tried it on made-up prices with calm and wild
stretches. When it named a length, that was usually right or one step away. When
the stretches lasted long, it often could not decide. The numbers are in the rules.

```method
{"method": "left_out"}
```

## Bad days are harder

Many people look at the past to learn how bad a day can be. So we asked each history
for its **bad day**: the fall that only 5 days in 100 went beyond. If the history is a
good guide, about 5 days in 100 of the next year should go beyond it too.

| History | Average share of days that were worse | Lowest and highest |
|---|---|---|
| 13 weeks | `#numbers.bad_days.91.worse percent 1` | `#numbers.bad_days.91.least_worse percent 1` to `#numbers.bad_days.91.most_worse percent 1` |
| 26 weeks | `#numbers.bad_days.182.worse percent 1` | `#numbers.bad_days.182.least_worse percent 1` to `#numbers.bad_days.182.most_worse percent 1` |
| 52 weeks | `#numbers.bad_days.364.worse percent 1` | `#numbers.bad_days.364.least_worse percent 1` to `#numbers.bad_days.364.most_worse percent 1` |
| 104 weeks | `#numbers.bad_days.728.worse percent 1` | `#numbers.bad_days.728.least_worse percent 1` to `#numbers.bad_days.728.most_worse percent 1` |
| Everything | `#numbers.bad_days.everything.worse percent 1` | `#numbers.bad_days.everything.least_worse percent 1` to `#numbers.bad_days.everything.most_worse percent 1` |

**One year was right on average, but not each time.** After some starting days almost no
day was worse than the bad day. After others, about twice as many were as expected.

**Everything was too gloomy.** Its bad day was a change of about
`#numbers.bad_days.everything.bad_day percent 0`, and far fewer days than expected were
worse. The first year in our data was a wild one, as the first
table shows, and a full history never forgets it. So the longest history was slightly
better for the whole picture, and worse for the bad days.

```method
{"method": "bad_days"}
```

## What this does not tell us

- **Where the price will go.** Knowing how large the days are says nothing about their
  direction tomorrow.
- **How bad the worst day can be.** The gap counts days. One terrible day in a year
  hardly moves it.
- **What is enough for something else.** We asked about the next year. The next week,
  or another market, may need another length.
- **That it will stay this way.** The starting days are four weeks apart, so the years
  after them overlap. Together they cover less than seven years, which is only a few
  different kinds of market.
- **What we would have found without looking.** We had already studied these prices in
  two articles, on [whether daily changes are
  random](https://mihaipopescu1985.github.io/BTC_pulse/articles/are-daily-returns-random/)
  and on [whether Bitcoin has become
  calmer](https://mihaipopescu1985.github.io/BTC_pulse/articles/has-bitcoin-become-calmer/).
  So we suspected that old days might mislead.

## How to check this

The prices are [one daily file](https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html#daily_price)
from one exchange, Binance, in [USDT](https://en.wikipedia.org/wiki/Tether_(cryptocurrency)),
a digital token that follows the US dollar. This is
[the exact file we used](https://raw.githubusercontent.com/MihaiPopescu1985/BTC_pulse/6ea1ce6a84bee9c9805740b18dc60a63b2cba3e6/datasets/daily_price.json),
up to `#meta.last_day date`. Changes are measured as
[logarithms](https://en.wikipedia.org/wiki/Logarithm), which is why the table says "about
5%": for small changes the two are nearly the same.

Every measured number here comes from
[`results.json`](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/how-much-history-is-enough/results.json).
It was written by
[`analysis.py`](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/how-much-history-is-enough/analysis.py),
and the folds above show parts of that file. You can also see [the price for the same
period](index.html?charts=price&from=2017-08-18&to=2026-12-27) on the dashboard.
