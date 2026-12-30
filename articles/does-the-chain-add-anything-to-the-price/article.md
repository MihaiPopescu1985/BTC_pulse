---
title: Does the chain add anything to the price?
date: 2026-12-30
status: published
summary: The price's own past helps to tell how far it will travel tomorrow. We measured whether a prediction gets better when it also knows what happened on the Bitcoin network, with the rules for the answer written down first. It did not, for how far or for which way.
question: If we already use the price's own past to predict its next day, does the prediction get better when we also use what the Bitcoin network shows?
answer: Not in a way that matters. We gave a simple prediction seven measures of the network, and it did not get better, neither for how far the price travels the next day nor for which way it goes. A small gain could still have been missed.
data: 6a3ed7e065be6a20989f310e51f31bf4a880fc28
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Every bitcoin payment is written in a public record, the chain. In
[another article](../does-the-price-move-first-or-the-chain/) we asked whether the chain or the price
moves first, and we could not show that either does. **But the chain could still be useful.** It may
know something about tomorrow that the price does not already tell us.

So we made two predictions of the same day. One knows only the price's past and the day of the
week. The other also knows what the chain showed. **With the chain, the prediction did not get better
in any way that matters.**

## What did we predict?

**Two things about the next day:** how far the price travels, from its lowest to its highest, and
which way it goes, and by how much.

| Prediction | What it knows |
|---|---|
| Price only | The day of the week, and how far and which way the price went, as averages of the last 1, 7 and 28 days |
| Price and chain | All of that, and seven things about the chain on the day before |

**The seven are the ones from the other article:** how much bitcoin moved, how many transactions
there were, what share of them were very large, what it cost to send, whether coins were split or
merged, whether the largest holders gained or lost, and whether more addresses held bitcoin. Each is
compared with its own last month.

In that article, two of them looked a little more useful than the others. We used all seven, because
these are nearly the same days. Picking the best ones after looking would make the chain seem better
than it is.

## How do we compare them?

**Each prediction learns only from the past.** It looks at the days that are already over and finds
the simple rule that fits them best. It keeps that rule for 28 days, with fresh
figures every day, and then learns again. We judged
`#numbers.judged.days count` days, from `#numbers.judged.first date` to
`#numbers.judged.last date`.

**Then we look at the errors.** The error is how far the prediction was from what happened. Large
misses count more: one that is twice as large counts four times. For how far the price travels, we use
a scale on which a few extreme days do not decide everything.

**The gain** is how much smaller the error gets when the chain is added. Below
zero, the chain made it worse.

**Each gain comes with a range:** the values that the true gain could reasonably have. We get it
from how much the gain changes between `#numbers.judged.periods count` periods of 28 days. It decides the
answer, and we take the first line that fits:

- **Yes:** the whole range is above zero, the gain is `#numbers.size percent 0` or more, and it is
  there in both halves of the period.
- **A little:** the whole range is above zero, but the gain is below `#numbers.size percent 0`, or it is
  missing in one half.
- **No:** the whole range is below `#numbers.size percent 0`. There may be a gain, but it is too small to
  matter.
- **Not clear:** anything else.

The `#numbers.size percent 0` is our choice. We
[wrote the rules down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/does-the-chain-add-anything-to-the-price/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/21438fd07db2e2cdaf9c970e3e0d0212c899cea1)
before we made any prediction with the real data. We expected no gain for which way the price goes, and a small or an
unclear one for how far it travels.

```method
{"method": "before"}
```

```method
{"method": "price_knows"}
```

```method
{"method": "day_before"}
```

```method
{"method": "errors"}
```

```method
{"method": "gain"}
```

```method
{"method": "answer"}
```

## The answer: no, for both

| With the chain added | Gain | Range |
|---|---|---|
| How far the price travels | `#numbers.how_far.gain percent 1` | `#numbers.how_far.low percent 1` to `#numbers.how_far.high percent 1` |
| Which way it goes | `#numbers.which_way.gain percent 1` | `#numbers.which_way.low percent 1` to `#numbers.which_way.high percent 1` |

**Both predictions got slightly worse, not better.** Both ranges include zero, so we cannot say that
the chain really hurts. A small loss is no surprise when there is little to learn. With seven more
things to look at, a prediction can learn patterns that were only luck, and that alone can make it a
little worse.

**Neither half of the period shows a gain that matters.** For how far, the gain was
`#numbers.how_far.first_half percent 1` in the first and `#numbers.how_far.second_half percent 1` in the
second. For which way, it was `#numbers.which_way.first_half percent 1` and
`#numbers.which_way.second_half percent 1`.

For how far, we had expected a small gain or an unclear answer. We were wrong.

### How far the price travels

The first row is the one we judged. The others were not judged, and are there to compare: each of the
seven alone, and how much was traded on the market.

```chart
{"chart": "gains", "of": "how_far"}
```

**None of the seven stands out.** The best one is bitcoin moved, with a gain of
`#numbers.how_far.each.bitcoin_moved.gain percent 1`. Its range just includes zero, and the best of seven
always looks a little better than it is.

### Which way the price goes

```chart
{"chart": "gains", "of": "which_way"}
```

Here too, nothing stands out.

## What does the price know by itself?

**About how far, a lot.** Compared with always saying the average so far, the price's past and the day
of the week make the error `#numbers.how_far.price_only.gain percent 0` smaller. This does not mean
that the prediction is that much closer, because large misses count more. Two reasons are likely: wild
days often follow wild days, and weekends are [quieter](../are-weekends-quieter/). So there is something
to predict here, and we did not see the chain add to it.

**About which way, nothing that we could see.** The gain is
`#numbers.which_way.price_only.gain percent 1`, and its range goes from
`#numbers.which_way.price_only.low percent 1` to `#numbers.which_way.price_only.high percent 1`.

## What about trading on the market?

**This one looked better than the chain.** Trading on an exchange is mostly not written on the chain. When
the prediction knows how much was traded the day before, its error for how far the price travels gets
`#numbers.how_far.trade_alone.gain percent 1` smaller. The range is above zero, and the gain is there in
both halves of the period.

**It is only a hint.** This figure was not in the rules that we saved. We added it before we ran the
analysis, and it is one of many that we looked at. It needs an article of its own. For which way the
price goes, it did not help.

**The chain did not help here either.** We also gave the trading to both predictions, and then added the
chain to one of them. The gain was `#numbers.how_far.knowing_trade.gain percent 1` for how far and
`#numbers.which_way.knowing_trade.gain percent 1` for which way.

## What if we look further ahead?

We also predicted the average of the next seven days. We did not judge it, because on made-up data this
was mostly not clear, even when the chain did help.

- **How far:** not clear. The gain is `#numbers.how_far.next_seven_days.gain percent 1`, and its range goes
  from `#numbers.how_far.next_seven_days.low percent 1` to
  `#numbers.how_far.next_seven_days.high percent 1`.
- **Which way:** the chain made it worse. The gain is
  `#numbers.which_way.next_seven_days.gain percent 1`, and its range goes from
  `#numbers.which_way.next_seven_days.low percent 1` to
  `#numbers.which_way.next_seven_days.high percent 1`.

## What this cannot tell you

- **That the chain never helps.** Our "no" is about these predictions: one simple recipe with
  seven measures. A prediction also has to learn how to use the chain, and part of what the chain knows
  is lost on the way. Another recipe, or another measure, may do better.
- **Whether there is a small gain.** We tried our rules on
  [made-up data](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/does-the-chain-add-anything-to-the-price/QUESTION.md#what-the-rules-do-on-made-up-series).
  They never said "yes" when there was nothing. But when the chain knew only a little, they mostly said
  "not clear", and sometimes "no".
- **What happens within a day.** We have one value for each day.
- **Whether anybody can earn from it.** That has [its own rules](../what-counts-as-predicting-the-price/).
- **What news or other markets would add.** They are not in our data.
