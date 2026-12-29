---
title: What counts as predicting the price?
date: 2026-12-29
status: draft
summary: Somebody is right about Bitcoin's direction 70% of the time. We tested made-up predictors on real prices to see whether that is enough, with the rules for the answer written down first.
question: Is being right 70% of the time enough to say that somebody can predict Bitcoin's price?
answer: It depends. In eight of our nine cases 70% was enough to beat simply holding bitcoin, and in one it was not. It matters how far ahead you predict and which moves you get right.
data: e82a2370c4dc6071ec06554425435e76c8d6ae0e
written: Claude Opus 5.6
---

Somebody says they are right about Bitcoin's direction seven times out of ten.
**Is that good?** It sounds good. But it does not say how large the moves were
that they got wrong, what they paid to buy and sell, or what they would have
earned by simply holding bitcoin.

In short: it depends. In `#numbers.enough_count` of our 9 cases, 70% was enough. In
the other one, a predictor had to be right `#numbers.highest_needed`% of the time.
So a percentage alone does not tell you whether somebody can predict the price.

This article does not try to predict anything. It sets the bar first, so that nobody
can move it later to fit a result.

## Predictors we made up

We cannot test every real predictor, so we made some up. We decided how often each one
is right, and let it trade on the real prices, from `#meta.first_day date` to
`#meta.last_day date`.

Each predictor says "up" or "down" before each period. After "up" it holds bitcoin.
After "down" it holds none, and earns nothing. Each time it buys or sells, it pays
`#numbers.rules.cost percent 1`, which is our assumption. It never borrows, and it never
bets that the price will fall.

Its **rival** makes no predictions. It buys bitcoin on the first day and keeps it. This
rival is strong: over these years the price became about `#numbers.grew.whole 0` times
higher.

We tried three distances: 1 day, 7 days and 28 days ahead. And we tried three kinds of
predictor, because there is more than one way to be right 70% of the time:

- **the same on all moves**;
- **better on large moves**: right more often when the price moves a lot;
- **better on small moves**: right more often when little happens.

For the last two, the chance of being right is 20 points higher at one end than the
average, and 20 points lower at the other. We chose those 20 points.

For each of the nine cases we made `#numbers.rules.predictors count` predictors. We then
looked for the **needed share**: how often they must be right so that
`#numbers.rules.most percent 0` of them end with more money than the rival. We ask for
that many, and not for half, because even a skilled predictor can have bad luck.

The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/what-counts-as-predicting-the-price/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/3c6e5219dbf524d833456ad039cf68bd6bd86564)
before we ran this.

```method
{"method": "chances"}
```

```method
{"method": "earned"}
```

```method
{"method": "needed_share"}
```

## The answer: it depends

Each mark is a needed share. Marks to the left of the dashed line mean that 70% is
enough.

```chart
{"chart": "needed"}
```

**How far ahead matters.** Take the predictor that is the same on all moves. It must be
right `#numbers.needed.days_1.even`% of the time for 1 day ahead,
`#numbers.needed.days_7.even`% for 7 days and `#numbers.needed.days_28.even`% for 28 days.
Somebody who predicts every day has `#numbers.luck.days_1.periods count` chances, so good
and bad luck mostly cancel out. Somebody who predicts 28 days ahead has only
`#numbers.luck.days_28.periods count`.

**Which moves you get right matters too.** For 28 days ahead, a predictor that is better
on large moves needs `#numbers.needed.days_28.large`%, and one that is better on small
moves needs `#numbers.needed.days_28.small`%. We made the kinds different, so it is no
surprise that they differ. What we learned is how much.

**The one case where 70% failed** is the last one: 28 days ahead, better on small moves.
With 70% right, only `#numbers.at_70.days_28.small percent 0` of those predictors beat
the rival. The others were right seven times out of ten, and would still have earned
more by simply holding.

**Less than 70% can be plenty.** For 1 and 7 days ahead, predictors that are better on
large moves needed only 50% or less. We did not try lower shares.

```method
{"method": "answer"}
```

## How sure is this?

**One case is right at the limit.** For 7 days ahead and better on small moves, the
needed share is exactly `#numbers.needed.days_7.small`%. If the weeks start on another
day, it can be `#numbers.starts.days_7.small.highest`%. So "eight of nine" could easily
have been seven.

**The years matter.** We cut the time into two halves. In the first, the price became
about `#numbers.grew.first_half 0` times higher, and in the second only
`#numbers.grew.second_half 1` times. The table shows the needed shares for the predictors
that are the same on all moves:

| Ahead | First half | Second half | All years |
|---|---|---|---|
| 1 day | `#numbers.halves.days_1.even.0`% | `#numbers.halves.days_1.even.1`% | `#numbers.needed.days_1.even`% |
| 7 days | `#numbers.halves.days_7.even.0`% | `#numbers.halves.days_7.even.1`% | `#numbers.needed.days_7.even`% |
| 28 days | `#numbers.halves.days_28.even.0`% | `#numbers.halves.days_28.even.1`% | `#numbers.needed.days_28.even`% |

When the price rises a lot, holding is hard to beat. In the first half, 70% was not
enough for 28 days ahead even without a weakness on large moves.

**The cost matters most to those who trade often.** Take the predictors that are better
on small moves. If each purchase or sale costs `#numbers.rules.high_cost percent 1`
instead of `#numbers.rules.cost percent 1`, the needed share for 1 day ahead goes from
`#numbers.needed.days_1.small`% to `#numbers.costs.days_1.high.small`%. For 28 days ahead
it goes only from `#numbers.needed.days_28.small`% to `#numbers.costs.days_28.high.small`%.

## What about luck?

Somebody with no skill at all can also be right often. The price rose on
`#numbers.luck.days_1.up percent 0` of the days, so even "always up" is right a little
more than half the time. And the fewer the predictions, the further luck can go:

| Ahead | Predictions | 1 in 20 without skill is right more than |
|---|---|---|
| 1 day | `#numbers.luck.days_1.periods count` | `#numbers.luck.days_1.bar percent 1` |
| 7 days | `#numbers.luck.days_7.periods count` | `#numbers.luck.days_7.bar percent 1` |
| 28 days | `#numbers.luck.days_28.periods count` | `#numbers.luck.days_28.bar percent 1` |

This is for one person who tries once. If a hundred people try, or one person tries a
hundred methods, up to about five of them pass this bar by luck alone.

```method
{"method": "luck"}
```

## The rules we will use

We want to try to predict the price in later articles. From now on, a prediction of
direction counts only when all of these are true:

1. What it predicts, and how far ahead, was written down before looking.
2. It is judged only on days that were not used to make it.
3. It is right more often than luck allows, for that number of predictions.
4. After costs, it ends with more money than simply holding bitcoin over the same time.
5. We say how many things we tried.

There is no percentage on the list. **When somebody shows you one, ask four things: how
far ahead, over how many predictions, after what costs, and compared with what?**

## What this cannot tell you

- **Whether anybody can predict the price.** Our predictors are made up.
- **What a real predictor would earn.** Ours are right or wrong independently each time.
  Real ones often have good and bad stretches, which makes luck matter more.
- **What is needed if you borrow, or bet that the price falls.** We left both out.
- **What will be needed in other years.** That depends on how much the price rises, and
  nobody knows that.
