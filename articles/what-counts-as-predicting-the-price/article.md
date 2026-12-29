---
title: What counts as predicting the price?
date: 2026-12-29
status: published
summary: Somebody is right about Bitcoin's direction 70% of the time. We tested made-up predictors on real prices to see whether that is enough, with the rules for the answer written down first.
question: Is being right 70% of the time enough to say that somebody can predict Bitcoin's price?
answer: It depends. In eight of our nine cases a 70% chance of being right was almost always enough to beat simply holding bitcoin, and in one it was not. It matters how far ahead you predict and which moves you get right.
data: e82a2370c4dc6071ec06554425435e76c8d6ae0e
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Somebody says they are right about Bitcoin's direction seven times out of ten. **Is that
good?** It sounds good. But it does not say how large the moves were that they got
wrong, what they paid to buy and sell, or what they would have earned by simply holding
bitcoin.

In short: it depends. Here "enough" means ending with more money than somebody who only
held bitcoin. In `#numbers.enough_count` of our 9 cases, 70% was enough. In the other
one, a predictor had to be right `#numbers.highest_needed`% of the time. So a percentage
alone does not tell you whether a prediction is worth anything.

This article does not try to predict anything. It sets the bar first, so that nobody can
move it later to fit a result.

## Predictors we made up

We cannot test every real predictor, so we made some up. We gave each one a chance of
being right, and let it trade on the real prices, from `#meta.first_day date` to
`#meta.last_day date`.

**That chance is not its final score.** A predictor with a 70% chance on each call can
end with a score a little higher or lower, as a fair coin does not always land on heads
half the time.

Each predictor says "up" or "down" before each period. After "up" it holds bitcoin.
After "down" it holds none, and earns nothing. Each time it buys or sells, it pays
`#numbers.rules.cost percent 1`, which is our assumption. It never borrows, and it never
bets that the price will fall.

Its **rival** makes no predictions. It buys bitcoin on the first day, pays the same cost
once, and keeps it. This rival is strong: over these years the price became about
`#numbers.grew.whole 0` times higher.

We tried three distances: 1 day, 7 days and 28 days ahead. And we tried three kinds of
predictor, because there is more than one way to be right 70% of the time:

- **the same on all moves**;
- **better on large moves**: right more often when the price moves a lot;
- **better on small moves**: right more often when little happens.

For the last two, the chance of being right is `#numbers.rules.lean_points` points
higher at one end than the average, and `#numbers.rules.lean_points` points lower at the
other. We chose that number.

For each of the nine cases we made `#numbers.rules.predictors count` predictors. We then
looked for the **needed share**: the chance of being right at which
`#numbers.rules.most percent 0` of them end with more money than the rival. We ask for that many, and not for
half, because even a skilled predictor can have bad luck.

The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/what-counts-as-predicting-the-price/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/3c6e5219dbf524d833456ad039cf68bd6bd86564)
before we ran this. We had already tried the method on made-up prices that rose about as
much as the real ones. They pointed to "it depends" too, with nearly the same needed
shares, so the answer was no surprise.

```method
{"method": "chances"}
```

```method
{"method": "earned"}
```

```method
{"method": "ahead_of_holding"}
```

```method
{"method": "needed_share"}
```

## The answer: it depends

Each mark is a needed share. Marks on the dashed line, or to the left of it, mean that
70% is enough.

```chart
{"chart": "needed"}
```

**How far ahead matters.** Take the predictor that is the same on all moves. It must be
right `#numbers.needed.days_1.even`% of the time for 1 day ahead,
`#numbers.needed.days_7.even`% for 7 days and `#numbers.needed.days_28.even`% for 28
days. Somebody who predicts every day has `#numbers.luck.days_1.periods count` chances,
so good and bad luck mostly cancel out. Somebody who predicts 28 days ahead has only
`#numbers.luck.days_28.periods count`.

**Which moves you get right matters too.** For 28 days ahead, a predictor that is better
on large moves needs `#numbers.needed.days_28.large`%, and one that is better on small
moves needs `#numbers.needed.days_28.small`%. We made the kinds different, so it is no
surprise that they differ. What the real prices add is how much.

**The one case where 70% failed** is the last one: 28 days ahead, better on small moves.
With a 70% chance, only `#numbers.at_70.days_28.small percent 0` of those predictors
beat the rival. The others had the same skill, but most had worse luck: their final
score was `#numbers.behind.right percent 0` on average. Still,
`#numbers.behind.reached percent 0` of them did reach 70%, and would have earned more by simply holding.

**Less than 70% can be plenty.** For 1 and 7 days ahead, predictors that are better on
large moves needed only `#numbers.needed.days_1.large`% or less. We did not try lower
shares.

## How sure is this?

**One case is right at the limit.** For 7 days ahead and better on small moves, the
needed share is exactly `#numbers.needed.days_7.small`%. If the weeks start on another
day, it can be `#numbers.starts.days_7.small.highest`%. So `#numbers.enough_count` of 9
could easily have been one fewer.

**We chose how strict to be.** We asked that `#numbers.rules.most percent 0` of the
predictors beat the rival. If half of them were enough, no case would need more than
`#numbers.half_ahead.highest`%, and the answer would be "yes, 70% is enough".

**We chose how different the kinds are.** With 30 points instead of
`#numbers.rules.lean_points`, predictors that are better on small moves would need
`#numbers.small_by_lean.points_30.days_1`%, `#numbers.small_by_lean.points_30.days_7`%
and `#numbers.small_by_lean.points_30.days_28`% for 1, 7 and 28 days, so 70% would not
be enough at any distance. With 10 points they would need
`#numbers.small_by_lean.points_10.days_1`%, `#numbers.small_by_lean.points_10.days_7`%
and `#numbers.small_by_lean.points_10.days_28`%.

**The years matter.** We cut the time into two halves. In the first, the price became
about `#numbers.grew.first_half 0` times higher, and in the second only
`#numbers.grew.second_half 1` times. The table shows the needed shares for the
predictors that are the same on all moves:

| Ahead | First half | Second half | All years |
|---|---|---|---|
| 1 day | `#numbers.halves.days_1.even.0`% | `#numbers.halves.days_1.even.1`% | `#numbers.needed.days_1.even`% |
| 7 days | `#numbers.halves.days_7.even.0`% | `#numbers.halves.days_7.even.1`% | `#numbers.needed.days_7.even`% |
| 28 days | `#numbers.halves.days_28.even.0`% | `#numbers.halves.days_28.even.1`% | `#numbers.needed.days_28.even`% |

When the price rises a lot, holding is hard to beat. In the first half, 70% was not
enough for 28 days ahead even without a weakness on large moves. Counting all three
kinds, 70% was enough in `#numbers.enough_counts.first_half` of 9 cases in the first
half, and in `#numbers.enough_counts.second_half` in the second.

Each half also has only half as many predictions, so luck counts for more. That is why
both halves can need more than all the years together.

**The cost matters most to those who trade often.** Take the predictors that are better
on small moves. If each purchase or sale costs `#numbers.rules.high_cost percent 1`
instead of `#numbers.rules.cost percent 1`, the needed share for 1 day ahead goes from
`#numbers.needed.days_1.small`% to `#numbers.costs.days_1.high.small`%. For 28 days
ahead it goes only from `#numbers.needed.days_28.small`% to
`#numbers.costs.days_28.high.small`%. At the higher cost, 70% is enough in
`#numbers.enough_counts.high_cost` of 9 cases. With no cost at all it is
`#numbers.enough_counts.no_cost`, as before.

## What about luck?

Somebody with no skill at all can also be right often. The price rose on
`#numbers.luck.days_1.up percent 0` of the days, so even "always up" is right a little
more than half the time. And the fewer the predictions, the further luck can go:

| Ahead | Predictions | 1 in 20 without skill is right more than |
|---|---|---|
| 1 day | `#numbers.luck.days_1.periods count` | `#numbers.luck.days_1.bar percent 1` |
| 7 days | `#numbers.luck.days_7.periods count` | `#numbers.luck.days_7.bar percent 1` |
| 28 days | `#numbers.luck.days_28.periods count` | `#numbers.luck.days_28.bar percent 1` |

A score of 70% is above the bar at all three distances. So it would show some skill,
even in the case where it was not enough to beat holding. **Being skilled and earning
more than holding are two different things.**

This is for one person who tries once. If a hundred people without skill try, or one
person tries a hundred useless methods, about five of them can pass this bar by luck
alone.

**Correction, 29 December 2026.** The table is not about everybody without skill. It is about
somebody whose chance is as good as always naming the more common direction. Somebody who
guesses like a coin has a lower chance, so fewer than 1 in 20 of them pass these bars, and
fewer than five in a hundred. The bars are the ones our rules use, and they stay as they are.
The answer of this article does not change.
[How good can a useless indicator look?](../how-good-can-a-useless-indicator-look/) shows both
kinds of luck side by side.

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
  Real ones may have good and bad stretches, and then luck would matter more.
- **What a score of 70% proves.** We set the chance of being right. A real person shows
  you only a score, and over few predictions the two can be far apart.
- **What is needed if you borrow, or bet that the price falls.** We left both out.
- **What will be needed in other years.** That depends on how much the price rises, and
  nobody knows that.
