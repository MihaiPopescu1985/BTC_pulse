---
title: How many days back should an indicator look?
date: 2026-12-30
status: published
summary: Many indicators look at the last 20 or 50 days, mostly out of habit. We measured which length says the most about the weeks that follow, with the rules for the answer written down first.
question: Does another length than the usual 20 or 50 days say more about what the next weeks will be like?
answer: No, as far as we can see. For how much is traded and how wild the days are, we saw little difference between one week and four. Whether falls are wilder than rises says only a little. For how straight the price goes and how often it turns, we could not show that any length says what the next weeks will be like.
data: 66458b7803e237c222672766af34e73a374e19ba
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Many indicators look at the last 20 days, and some at the last 50. **But why 20, and not 10
or 100?** Mostly out of habit, it seems.

So we measured it. We tried seven lengths, from one week to half a year, on five properties of
the market. **None of them was clearly better than the usual ones.** For some
properties we saw little difference between one week and four. For others, we could not show
that any length says something about the weeks that come next.

## What makes a length good?

**A length is good when the last days say the most about the same thing in the next
`#numbers.ahead count` days.** If the last days were wild, will the next ones be wild too?

We never ask whether the price goes up or down. If we tried many lengths on that question, one
of them would look good by luck, as
[another article](../how-good-can-a-useless-indicator-look/) shows.

These are the five properties:

- **Trading:** how much is traded each day.
- **Wildness:** how much the price changes from day to day.
- **Falls:** whether the falls are wilder than the rises.
- **Turning:** how often the direction changes from one day to the next.
- **Straightness:** whether the price goes straight to where it ends, or back and forth.

**First, whole weeks.** Weekends are
[quieter than weekdays](../are-weekends-quieter/). Twenty days hold sometimes five weekend
days and sometimes six, so an indicator can move when nothing has happened. That is why we use
21 days in place of 20, and 49 in place of 50. We call these the present lengths. For turning
it is 49 days, and for the other four 21.

**Then we score each length.** We stood on each of `#numbers.judged.days count` days, from
`#numbers.judged.first date` to `#numbers.judged.last date`. On each day we asked how high the
indicator was compared with the year before, and how high the next `#numbers.ahead count` days
turned out to be, compared with a year too. The **agreement** says how well the two go
together. At 1 they always match, and at 0 the indicator says nothing. Below 0 they go
opposite ways: when one is high, the other tends to be low.

We change a length only if another one is better by more than luck, by at least
`#numbers.gain 2`, and in both halves of the period. "More than luck" means that luck alone
would give such a result less than 5% of the time. For wildness we already had a hint:
[an earlier article](../can-the-size-of-a-move-be-predicted/) had tried a few lengths on the
next day, and they did about as well as each other. The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/how-many-days-back-should-an-indicator-look/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/76a9695e1391e407c6240bb8982d4cb857ab3ae2)
before we ran this.

```method
{"method": "ranks_now"}
```

```method
{"method": "ranks_ahead"}
```

```method
{"method": "result"}
```

## The answer: no better length found

The figure shows the agreement of every length. The bar in the
stronger colour is the present one.

```chart
{"chart": "agreement"}
```

| | Result |
|---|---|
| Trading | Keep 21 days |
| Wildness | Keep 21 days |
| Falls | Keep 21 days |
| Turning | None shown to work, 49 days stay |
| Straightness | None shown to work, 21 days stay |

**Trading and wildness: little difference from one to four weeks.** From 7 to 28 days the bars are
almost the same height: `#numbers.properties.wildness.lengths.days_7.agreement 2` and
`#numbers.properties.wildness.lengths.days_28.agreement 2` for wildness, and even closer for
trading. Much longer is not better: for trading, 182 days did clearly worse
than 21.

**Falls: only a little.** Even the highest agreement, with 14 days, is only
`#numbers.properties.falls.lengths.days_14.agreement 2`. With 7 and 14 days it was above zero by
more than luck usually gives, but only just. With 21 days it was not. The bar for 21 days is
higher than the one for 7, but it changed more from one period to another, so we are less sure
of it. The shorter lengths were not clearly better than 21 either, so by our rules 21 stays.

**Turning: not shown to work.** The bar for 49 days is about as high as the best one for falls.
But in the first half of the days the agreement was
`#numbers.properties.turning.lengths.days_49.first_half 2`, and in the second half only
`#numbers.properties.turning.lengths.days_49.second_half 2`. Something that comes and goes like
this may be luck.

**Straightness: not shown to work.** Its agreements are below zero, and we come back to this
below.

Turning and straightness still describe the days that have passed. But their length is only a
habit.

```method
{"method": "parts"}
```

## Is it the other way round for straightness?

All seven bars for straightness are below zero. That would mean that after straight weeks,
the next weeks go more back and forth. Our rules did not ask about this, so we checked it only
after we saw the result.

**It is a hint, and it may be luck.** The lowest is 49 days, at
`#numbers.properties.straightness.lengths.days_49.agreement 2`. When we count that we tried
seven lengths, luck would give something this far from zero about
`#numbers.properties.straightness.lengths.days_49.p_not_zero percent 0` of the time, just above
our 5%. But this depends on how we cut the days into pieces for the test. In
`#numbers.properties.straightness.cut_elsewhere.not_zero count` of the
`#numbers.properties.straightness.cut_elsewhere.places count` ways to cut them, it would have been
below 5%.

**Two things speak against it.** Almost all of it is in the second half of the days: at 49 days
the agreement was `#numbers.properties.straightness.lengths.days_49.first_half 2`, and then
`#numbers.properties.straightness.lengths.days_49.second_half 2`. And when we look 56 days
ahead in place of 28, it is almost gone:
`#numbers.properties.straightness.also_ahead.days_56.days_49 2`. So it is something to test
again on new days.

## What if we look further ahead?

We also asked about the next 14 days and the next 56. This does not decide anything.

The picture for trading stayed nearly the same. For wildness the best length moved around, with
no clear pattern: 14 days back for the next 14, 7 back for the next 28, and 49 back for the
next 56. The differences are small, and we did not test them.

## How sure is this?

**"Keep" does not mean "the best".** Before we looked at the real prices, we tried our rules
on made-up ones. They almost never made a wrong change. But even when the present length was
far too long, they missed the right change more often than they made it. The numbers are in the
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/how-many-days-back-should-an-indicator-look/QUESTION.md).
So we can say that nothing was shown to be better, and no more than that.

**There are fewer separate days than it seems.** Two days next to each other share almost all
of their past and their future. So we counted the `#numbers.judged.days count` days as only
`#numbers.judged.blocks count` separate pieces.

**Only just, for falls.** With the days cut in other places, the result for falls would have been
"not shown to work" in a few cases. For
`#numbers.properties.falls.cut_elsewhere.above_zero count` of the
`#numbers.properties.falls.cut_elsewhere.places count` ways to cut them, it stays as it is.

**The agreement was not the same in the two halves.** For trading at 21 days it was
`#numbers.properties.trading.lengths.days_21.first_half 2` in the first half of the days, and
`#numbers.properties.trading.lengths.days_21.second_half 2` in the second, which starts on
`#numbers.judged.second_half_from date`. We had already planned to measure the
lengths again every January, in a new article, starting in 2028.

## What this cannot tell you

- **Which way the price will go.** We did not ask.
- **The best length for something else.** Somebody who wants to know about tomorrow, or about
  next year, may need another one.
- **Anything about the lengths between.** We tried seven, and not 10 or 100.
- **What other markets do.** The price and the volume are from one exchange, Binance.
