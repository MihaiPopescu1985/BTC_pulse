---
title: How good can a useless indicator look?
date: 2026-12-29
status: published
summary: Try enough indicators and one of them will look good by luck. We made a thousand out of random numbers and picked the best on real prices, with the rules for the answer written down first.
question: If we try a thousand useless indicators, will the best one beat holding bitcoin?
answer: Yes, when a trade costs 0.1%. In every one of our searches the best useless indicator ended with more money than holding, by luck alone. In the years after, it usually ended with less.
data: e82a2370c4dc6071ec06554425435e76c8d6ae0e
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Somebody shows you an indicator that would have earned more than simply holding bitcoin.
**How many others did they try before they found it?**

We tried a thousand that cannot work, because we made them out of random numbers. Then we
picked the one that would have earned the most on the real prices. We did this
`#numbers.rules.searches count` times for each of two kinds of indicator.

**The best one beat holding every time.** It typically ended with
`#numbers.kinds.jumpy.searched.best_of_1000.money 1` times the money of somebody who only
held bitcoin for one kind, and `#numbers.kinds.slow.searched.best_of_1000.money 1` times for
the other. In the years after, it typically ended with less than they did.

## A thousand useless indicators

An indicator is a number for each day that is supposed to say where the price goes next.
Ours are random, so they know nothing about the price. We made two kinds:

- **jumpy**: a new random number every day;
- **slow**: it changes a little each day, and stays on the same side of zero for about ten
  days on average. Many real indicators are slow, because they are averages of many days.

When the number is above zero, the indicator says "up", and we hold bitcoin the next day.
When it is below zero, we hold none and earn nothing. Each purchase or sale costs
`#numbers.rules.cost percent 1`, which is our assumption.

The **rival** makes no predictions. It buys bitcoin on the first day, pays the same cost
once, and keeps it.

We cut the days into two halves. In the first, from `#meta.first_day date` to
`#numbers.parts.searched.last_day date`, we **search**: we make
`#numbers.rules.indicators count` indicators and keep the one that ends with the most
money. We call it the **winner**. In the second, from `#numbers.parts.after.first_day date`
to `#meta.last_day date`, we only watch what the winner does.

One search could be lucky, so we repeated it `#numbers.rules.searches count` times for each
kind, always with new indicators. The amounts of money below are for the winner in
the middle: half of the winners did better, and half did worse.

The answer is "yes" if the winners of both kinds beat holding in at least
`#numbers.rules.most percent 0` of the searches, "no" if both do in 5% or less, and "it
depends" for anything else. The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/how-good-can-a-useless-indicator-look/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/85ae327a14802609a3be16af7dec099eb4e22518)
before we ran this. We had already tried the method on made-up prices. There the slow winner
always beat holding, so we expected that, and we were unsure about the jumpy one. We also did
not know how good the winners would look.

```method
{"method": "useless"}
```

```method
{"method": "traded"}
```

```method
{"method": "against_holding"}
```

```method
{"method": "search"}
```

## The answer: yes

Each row shows the best of that many tries: its money for each 1 that holding ends with.
Marks to the right of the dashed line beat holding. The last row is what the best of a
thousand did in the years after. Each step along the bottom is ten times more money.

```chart
{"chart": "tries"}
```

**A winner needs no skill.** Out of a thousand, the best jumpy indicator typically ended with
`#numbers.kinds.jumpy.searched.best_of_1000.money 1` times the money of holding, and the best
slow one with `#numbers.kinds.slow.searched.best_of_1000.money 1` times. All of the winners
beat holding: `#numbers.kinds.jumpy.searched.best_of_1000.ahead percent 0` for the jumpy kind
and `#numbers.kinds.slow.searched.best_of_1000.ahead percent 0` for the slow kind.

**The trying does it.** A useless indicator rarely beats holding: only
`#numbers.kinds.jumpy.searched.any_ahead percent 0` of the jumpy ones and
`#numbers.kinds.slow.searched.any_ahead percent 0` of the slow ones did. But the best of 10
slow ones did in `#numbers.kinds.slow.searched.best_of_10.ahead percent 0` of the searches,
and the best of 100 in `#numbers.kinds.slow.searched.best_of_100.ahead percent 0`. The jumpy
kind needs more tries: `#numbers.kinds.jumpy.searched.best_of_10.ahead percent 0` for the best
of 10, and `#numbers.kinds.jumpy.searched.best_of_100.ahead percent 0` for the best of 100.

**Slow ones look better mostly because they trade less.** The typical slow winner bought or
sold `#numbers.kinds.slow.trades count` times, and the typical jumpy one
`#numbers.kinds.jumpy.trades count` times. If trading were free, the two would be close:
`#numbers.kinds.slow.costs.none.money 1` and `#numbers.kinds.jumpy.costs.none.money 1` times
the money of holding.

## What the winner does next

It goes back to being useless. In the years after, the jumpy winner typically ended with
`#numbers.kinds.jumpy.after.best_of_1000.money 2` times the money of holding, and the slow
one with `#numbers.kinds.slow.after.best_of_1000.money 2` times. Its luck had to end: a
random number does not know that it won.

It ends with less than holding mostly because it pays for its trades. If trading were free in
those years, the same winners would have ended with
`#numbers.kinds.jumpy.after_free 2` and `#numbers.kinds.slow.after_free 2` times.

**But one good result in new years proves little.** The slow winner still beat holding there
in `#numbers.kinds.slow.after.best_of_1000.ahead percent 0` of the searches. Any useless slow
indicator did so just as often: `#numbers.kinds.slow.after.any_ahead percent 0`. Holding was
easier to beat in those years, because the price became only about
`#numbers.parts.after.grew 1` times higher. In the years we searched it became about
`#numbers.parts.searched.grew 0` times higher.

## How to see through it

**Ask how often it was right.** The slow winner was right on
`#numbers.kinds.slow.searched.best_of_1000.right percent 1` of the days. That sounds a little
better than a coin. But the price rose on `#numbers.parts.searched.up percent 1` of those
days, so somebody who always says "up" would have been right as often. The winner
earned more only because, by luck, it was right on the larger moves: the price typically moved
`#numbers.kinds.slow.moved.right percent 1` on the days it was right, and
`#numbers.kinds.slow.moved.wrong percent 1` on the others.

**Test it on new years, against a bar for luck.** In
[What counts as predicting the price?](../what-counts-as-predicting-the-price/) we said that a
prediction has to do both: be right more often than luck allows, and end with more money than
holding. It is also judged only on days that were not used to make it. In the years after,
only `#numbers.kinds.jumpy.after.best_of_1000.both percent 1` of the jumpy winners and
`#numbers.kinds.slow.after.best_of_1000.both percent 1` of the slow ones did both.

**How high that bar is matters a lot.** There are two ways to set it for the years we
searched:

| Whose luck | A coin's | Always "up" |
|---|---|---|
| Chance of being right on a day | 50% | `#numbers.parts.searched.up percent 1` |
| 1 in 20 is right on more than | `#numbers.parts.searched.coin_bars.tries_1 percent 1` | `#numbers.parts.searched.bars.tries_1 percent 1` |
| Jumpy winners that do both | `#numbers.kinds.jumpy.searched.best_of_1000.both_by_a_coin percent 0` | `#numbers.kinds.jumpy.searched.best_of_1000.both percent 1` |
| Slow winners that do both | `#numbers.kinds.slow.searched.best_of_1000.both_by_a_coin percent 0` | `#numbers.kinds.slow.searched.best_of_1000.both percent 1` |

The second column is for somebody whose chance on each day is as good as that of always
saying "up".

Our indicators say "up" about half of the time, so their luck is that of a coin. Measured
against a coin, most of the winners would have fooled us in the years we searched. Our rules
use the harder bar, and it stops almost all of them.

**The bar must rise with the number of tries.** We picked our winners by money. Somebody could
also pick the one that was right most often. For the luckiest of a thousand, the coin's bar
goes up from `#numbers.parts.searched.coin_bars.tries_1 percent 1` to
`#numbers.parts.searched.coin_bars.tries_1000 percent 1`, and ours from
`#numbers.parts.searched.bars.tries_1 percent 1` to
`#numbers.parts.searched.bars.tries_1000 percent 1`. So from now on, when we try many things
in an article, we will use our bar for that many tries. If the things resemble one another,
it is stricter than it needs to be.

```method
{"method": "bar"}
```

## How sure is this?

**The cost matters, and a small change is enough.** If each purchase or sale costs
`#numbers.rules.little_more percent 2` instead of `#numbers.rules.cost percent 1`, and we pick
the winners again, the jumpy ones beat holding in
`#numbers.kinds.jumpy.costs.little_more.ahead percent 0` of the searches. That is below our
limit, so the answer would be "it depends". At `#numbers.rules.high_cost percent 1` they almost
never do: `#numbers.kinds.jumpy.costs.high.ahead percent 1`. The slow winners beat holding in
`#numbers.kinds.slow.costs.high.ahead percent 0` of the searches even then.

**The years do not change the answer.** We also searched in the second half of the days.
All of the winners beat holding there too, and they typically ended with
`#numbers.kinds.jumpy.swapped.searched.money 1` times the money of holding for the jumpy kind and
`#numbers.kinds.slow.swapped.searched.money 1` times for the slow kind.

We added the figures for other costs, for the swapped years and for the coin after we had
seen the first results.

## What this cannot tell you

- **Whether a real indicator is useful.** We tested none.
- **How many tries somebody else made.** Only they can tell you, so ask.
- **What a thousand real indicators would do.** Real ones resemble one another, so a thousand
  of them are fewer than a thousand separate tries.
- **What happens in other years.** How much the price rises, and how much it
  moves from day to day, both change the figures.
