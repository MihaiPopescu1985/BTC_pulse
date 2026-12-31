---
title: Is there a hidden force behind Bitcoin's price and chain?
date: 2026-12-31
status: published
summary: The price and the network change every day. We measured whether something unseen pushes them together, with the rules for the answer written down first.
question: Do Bitcoin's price and its network move together as if something unseen pushed them, and is it one thing or several?
answer: We found none that both feel strongly and that stays the same. The market has a force of its own, which comes in storms, and the network feels it only a little. The network had one too, but it was not the same before and after the start of 2023. Our rules can miss a weak force that both share.
data: 711116fafa3245283f158f8d7e9fd956a96042e5
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

An apple falls, and nothing is seen to pull it. People described that pull long before anybody
could say what it was. **Can we do the same with Bitcoin?**

Every day the price travels some distance, bitcoin is traded, coins are sent and fees are paid.
On some days several of these are unusual at once. Maybe something we cannot see pushes them all.

We looked for it in `#numbers.days.older.n count` days, up to `#numbers.days.older.last date`. Then
we checked `#numbers.days.closed.n count` later days, up to `#numbers.days.closed.last date`, to see
whether it was still there.

**We found no force that both the market and the network feel strongly, before and after.** One
belongs to the market, and the network feels it only a little. The network had one of its own, but it
changed. A weak force that both share is still possible, because our rules can miss one.

## What do we mean by a force?

Imagine boats on a lake. You cannot see the wind, but if the boats rock at the same moments,
something moves them all. If some rock while others stay calm, there may be two winds.

Our boats are six measures of each day. Two are about the market, where bitcoin is bought and sold:

- **Price distance:** how far the price travelled, from its lowest to its highest.
- **Traded:** how much bitcoin was traded on the Binance exchange.

Four are about the network, where payments are written down:

- **Bitcoin moved:** how much was sent.
- **Transactions:** how many there were.
- **Fee rate:** what it cost to send.
- **Merging:** whether people merged many coins into fewer, or split them into more.

So "force" is a picture. What we measure is whether several of these are unusual on the same days.
**It is not about whether the price rises or falls.**

## How do you count what you cannot see?

**First we take away what we know.** Bitcoin grows over the years, and
[weekends are quieter](../are-weekends-quieter/). So we compare each day with the same weekday in
the `#numbers.limits.weeks count` weeks before it. What is left says whether the day was unusual for
its time.

```method
{"method": "unusual"}
```

**Then we count.** A standard method, factor analysis, looks at how the six move together and finds
the few hidden causes that would explain it.

**Luck invents forces too.** To see how many, we pair the days of one measure with days of another
measure from a different time. That breaks almost any real link. We did this
`#numbers.limits.moves count` times, and count a force only when it is stronger than what luck gave
in 95 of 100 tries.

```method
{"method": "count"}
```

**Then we ask who feels it.** Each measure gets a number for each force. At 0 it does not feel it at
all, and at 1 the force explains it completely. A minus means that it goes the other way, and the size
counts the same. We say that a measure feels a force from `#numbers.limits.feels 1`.

**At last, we look at the later days.** A force counts as confirmed only if nearly the same one is found
again, using only those days. And it is shared only if at least one measure of the market and one
of the network feel it, in both periods.

```method
{"method": "compared"}
```

We [wrote the rules down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/is-there-a-hidden-force-behind-bitcoin/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/17a19e438a622e5c8a7c59fef95dd90c8ae177ff)
before we counted any forces. The later days were not completely new to us:
[an earlier article](../does-the-price-move-first-or-the-chain/) had used them to compare the price with
the network. So we already expected some link on the same day.

## The answer: separate forces

We found `#numbers.counts.older.forces count` forces in the earlier days and
`#numbers.counts.closed.forces count` in the later ones. Only `#numbers.confirmed count` of them is
the same in both.

| | Up to 2022 | From 2023 on | The same one? |
|---|---|---|---|
| The market's force | Found | Found | **Yes** |
| The network's force | Found | Found | **No** |

The "yes" rests mostly on the two measures of the market. What the network feels of that force changed
more, as the first figure shows.

By our rules the answer is separate forces: the market's force does not count as shared with the
network. It is also the only one that we could confirm, so we cannot say how many there are.

### The market's force

```chart
{"chart": "felt", "of": "market"}
```

The price distance and the amount traded feel it strongly, in both periods.

**The network feels it too, but less, and not always in the same place.** Up to 2022 it showed most in
the fee rate, at `#numbers.forces.0.older.fee_rate 2`. From 2023 on it showed most in how much bitcoin
moved, at `#numbers.forces.0.closed.moved 2`. That is above our limit, so the later days alone would
have given us a shared force. But in the earlier days the same measure was only at
`#numbers.forces.0.older.moved 2`, and we had asked for both.

**So this was close.** On
[made-up days](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/is-there-a-hidden-force-behind-bitcoin/QUESTION.md#what-the-rules-do-on-made-up-days),
our rules hardly ever called a force shared when all six felt it only weakly. Here the market feels
its force strongly and the network weakly, and our rules say "not shared" to that as well.

### The network's force

```chart
{"chart": "felt", "of": "chain"}
```

**Up to 2022** it was mostly about how busy the network was. Days with more transactions were somewhat
more often days when more bitcoin moved and the fees were higher. Only the transactions pass our
limit, and bitcoin moved just misses it.

**From 2023 on** it is almost only about merging and splitting. On days with more transactions, people now
tend to split coins, and more bitcoin does not move. The two pictures are too different to call them
one force.

**Some of this may be simple arithmetic.** The number of blocks found in a day is partly luck, and more
blocks hold more transactions and more bitcoin. That luck starts again every day. But this force does
not: the next day is like the day before at
`#numbers.after_the_review.network_force_memory.older.1 2` up to 2022, and at
`#numbers.after_the_review.network_force_memory.closed.1 2` after, where 1 is exactly alike. So the luck
of the blocks cannot be all of it. Merging and transactions are also counted from the same payments,
and that can tie them together.

We do not know why it changed. We chose the start of 2023 as the border before looking, so the change
itself may have come earlier or later.

## What is the market's force like?

**It comes in storms.** We can give each day a strength, and ask how much it looks like the strength
some days later. 1 would be exactly alike, and 0 not at all:

| Days later | Up to 2022 | From 2023 on |
|---|---|---|
| 1 | `#numbers.forces.0.described.older.memory.1 2` | `#numbers.forces.0.described.closed.memory.1 2` |
| 7 | `#numbers.forces.0.described.older.memory.7 2` | `#numbers.forces.0.described.closed.memory.7 2` |
| 14 | `#numbers.forces.0.described.older.memory.14 2` | `#numbers.forces.0.described.closed.memory.14 2` |
| 30 | `#numbers.forces.0.described.older.memory.30 2` | `#numbers.forces.0.described.closed.memory.30 2` |
| 60 | `#numbers.forces.0.described.older.memory.60 2` | `#numbers.forces.0.described.closed.memory.60 2` |

A strong day is usually followed by another strong one. After a month little is left. Part of that
comes from our method, which takes away everything that changes slowly.

These are its ten strongest days in each period:

| | Up to 2022 | From 2023 on |
|---|---|---|
| 1 | `#numbers.forces.0.described.older.strongest_days.0 date` | `#numbers.forces.0.described.closed.strongest_days.0 date` |
| 2 | `#numbers.forces.0.described.older.strongest_days.1 date` | `#numbers.forces.0.described.closed.strongest_days.1 date` |
| 3 | `#numbers.forces.0.described.older.strongest_days.2 date` | `#numbers.forces.0.described.closed.strongest_days.2 date` |
| 4 | `#numbers.forces.0.described.older.strongest_days.3 date` | `#numbers.forces.0.described.closed.strongest_days.3 date` |
| 5 | `#numbers.forces.0.described.older.strongest_days.4 date` | `#numbers.forces.0.described.closed.strongest_days.4 date` |
| 6 | `#numbers.forces.0.described.older.strongest_days.5 date` | `#numbers.forces.0.described.closed.strongest_days.5 date` |
| 7 | `#numbers.forces.0.described.older.strongest_days.6 date` | `#numbers.forces.0.described.closed.strongest_days.6 date` |
| 8 | `#numbers.forces.0.described.older.strongest_days.7 date` | `#numbers.forces.0.described.closed.strongest_days.7 date` |
| 9 | `#numbers.forces.0.described.older.strongest_days.8 date` | `#numbers.forces.0.described.closed.strongest_days.8 date` |
| 10 | `#numbers.forces.0.described.older.strongest_days.9 date` | `#numbers.forces.0.described.closed.strongest_days.9 date` |

Nine of the ten later ones are in two short periods of 2026. We did not look for what happened on
these days. After any storm it is easy to find a story that explains it.

**It does not choose a side.** Its strength has almost nothing to do with whether the price rose or
fell that day: `#numbers.forces.0.described.older.direction 2` and
`#numbers.forces.0.described.closed.direction 2`, where 0 is no relation.

## Is it really unseen?

**Maybe not.** The distance of the price and the amount traded are both the market itself. Wild prices
can make people trade, and heavy trading can move the price. Then one pushes the other, and nothing
hidden is needed. From days alone we cannot tell the two apart.

What we can say is narrower. **Whatever makes the market wild shows much less on the network.** The two
live partly separate lives.

## Would other choices change the answer?

We compared each day with the `#numbers.limits.weeks count` weeks before it. With 8 or with 26 weeks
the answer is the same: `#numbers.other_weeks.8.confirmed count` confirmed force each time, and it is
the market's.

The limit for feeling a force matters more. We chose `#numbers.limits.feels 1` before looking. With
half of it, which we tried only after we saw the results, the bitcoin moved would just have felt the market's force in both periods, and we would have
called it shared.

## What this cannot tell you

- **What the force is.** News, habits, other markets, or many people deciding at once would all look
  the same here.
- **A weak force that both share.** Our rules can miss it, as we said above.
- **Forces that are related to each other.** The method looks for forces that have nothing to do with
  one another.
- **A force that only one of the six feels.** It looks like that measure's own noise.
- **A slow one.** Whatever changes over many months was taken away at the start.
- **What happens within a day.** We have one value for each day.
- **Anything about tomorrow's price.** All six are measured on the same day.
