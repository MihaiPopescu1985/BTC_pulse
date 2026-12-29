---
title: How good can a useless indicator look?
date: 2026-12-29
status: draft
summary: Try enough indicators and one of them will look good by luck. We made a thousand out of random numbers and picked the best on real prices, with the rules for the answer written down first.
question: If we try a thousand useless indicators, will the best one beat holding bitcoin?
answer: Yes. In every one of our searches the best useless indicator ended with more money than holding, by luck alone. In the years after, it usually ended with less.
data: e82a2370c4dc6071ec06554425435e76c8d6ae0e
written: Claude Opus 5.6
---

Somebody shows you an indicator that would have earned more than simply holding bitcoin.
**How many others did they try before they found it?**

We tried a thousand that cannot work, because we made them out of random numbers. Then we
picked the one that would have earned the most on the real prices. We did this
`#numbers.rules.searches count` times for each of two kinds of indicator.

**The best one beat holding every time.** For one kind, it typically ended with
`#numbers.kinds.slow.searched.best_of_1000.money 1` times the money of somebody who
only held bitcoin. In the years after, it typically ended with
`#numbers.kinds.slow.after.best_of_1000.money 2` times.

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
kind, always with new indicators. The figures below are for the winner in the middle: half
of the winners did better, and half did worse.

The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/how-good-can-a-useless-indicator-look/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/85ae327a14802609a3be16af7dec099eb4e22518)
before we ran this. We had already tried the method on made-up prices. There the slow winner
always beat holding and the jumpy one mostly did, so a "yes" was no big surprise. What we
did not know is how good the winner would look.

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

Each mark shows the winner's money for each 1 that holding ends with. Marks to the right
of the dashed line beat holding.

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
`#numbers.kinds.slow.searched.any_ahead percent 0` of the slow ones did. But the best of
only 10 slow ones did in `#numbers.kinds.slow.searched.best_of_10.ahead percent 0` of the
searches, and the best of 100 in
`#numbers.kinds.slow.searched.best_of_100.ahead percent 0`.

**Slow ones look better** partly because they trade less, and so pay less.

## What the winner does next

It goes back to being useless. In the years after, the jumpy winner typically ended with
`#numbers.kinds.jumpy.after.best_of_1000.money 2` times the money of holding, and the slow
one with `#numbers.kinds.slow.after.best_of_1000.money 2` times. That had to happen: a
random number does not know that it won.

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
earned more only because, by luck, it was right on days when the price moved a lot.

**Our own rules stop almost all of them.** In
[What counts as predicting the price?](../what-counts-as-predicting-the-price/) we said that a
prediction has to be right more often than luck allows, and also end with more money than
holding. Even in the years we searched, only
`#numbers.kinds.jumpy.searched.best_of_1000.both percent 1` of the jumpy winners and
`#numbers.kinds.slow.searched.best_of_1000.both percent 1` of the slow ones did both.

**The bar must rise with the number of tries.** We picked our winners by money. Somebody could
also pick the one that was right most often. In the years we searched, one useless indicator
has a chance of 1 in 20 to be right on more than
`#numbers.parts.searched.bars.tries_1 percent 1` of the days. For the luckiest of a thousand,
the same chance needs a bar of `#numbers.parts.searched.bars.tries_1000 percent 1`. So from
now on, when we try many things in an article, we will use the bar for that many tries.

```method
{"method": "bar"}
```

## How sure is this?

**The cost matters.** If each purchase or sale costs `#numbers.rules.high_cost percent 1`
instead of `#numbers.rules.cost percent 1`, the jumpy winner almost never beats holding: only
in `#numbers.kinds.jumpy.high_cost.ahead percent 1` of the searches. It trades too often. The
slow winner still does in `#numbers.kinds.slow.high_cost.ahead percent 0`. By our rules, the
answer would then be "it depends".

**The years do not change the answer.** We also searched in the second half of the days.
All of the winners beat holding there too, and they typically ended with
`#numbers.kinds.jumpy.swapped.searched.money 1` times its money for the jumpy kind and
`#numbers.kinds.slow.swapped.searched.money 1` times for the slow kind.

We added these two checks after we had seen the first results.

## What this cannot tell you

- **Whether a real indicator is useful.** We tested none.
- **How many tries somebody else made.** Only they can tell you, so ask.
- **What a thousand real indicators would do.** Real ones resemble one another, so a thousand
  of them are fewer than a thousand separate tries.
- **What happens in other years.** The more the price rises, the harder holding is to beat.
