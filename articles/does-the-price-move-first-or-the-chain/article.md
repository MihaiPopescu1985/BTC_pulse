---
title: Does the price move first, or the chain?
date: 2026-12-30
status: draft
summary: Bitcoin's own records show how much is sent, what it costs and who holds it. We measured whether they change before the price moves or after it, with the rules for the answer written down first.
question: When something unusual happens on the Bitcoin network, does the price move after it, or has it moved before?
answer: We could not show that either comes first. Nothing we measured on the network said much about which way the price goes the next day. For how far it goes, any link to the next day is small, and the clearest links are on the same day.
data: 6a3ed7e065be6a20989f310e51f31bf4a880fc28
written: Claude Opus 5.6
---

Every bitcoin payment is written in a public record, the chain. So people watch it: when a lot
of bitcoin moves, they expect the price to move next. **But maybe it is the other way round, and
the chain only reacts to the price.**

We checked `#numbers.judged.days count` days. **We could not show that either comes first.** What
links them happens mostly on the same day. And nothing we measured on the chain said much about
whether the price would go up or down the next day.

## What did we compare?

**Two things about the price of a day:** how far it travelled, from its lowest to its highest,
and which way it went.

**Seven things about the chain:**

- **Bitcoin moved:** how much was sent.
- **Transactions:** how many there were.
- **Very large ones:** what share of them moved 1000 bitcoin or more.
- **Fee rate:** what it cost to send.
- **Splitting:** whether coins were split into more coins or merged into fewer.
- **Largest holders:** whether addresses with 1000 bitcoin or more gained or lost.
- **Addresses:** whether more addresses held bitcoin.

For each pair we asked twice. Does today's price say something about tomorrow on the chain?
And does today on the chain say something about tomorrow's price?

## How do we know that a day says something new?

**We take out what was known already.** Weekends are [quieter](../are-weekends-quieter/), and a
wild day is often followed by another. So we compare each day with its own last month. Then we
take out what the day of the week and the last seven days already say about tomorrow. We
look only at what is left. For which way the price goes, we use the change itself.

**Then we measure the link.** At 0, today in the one says nothing new about tomorrow in the
other. At 1, or at −1, it says everything. We decided that a link matters from
`#numbers.size 1`. That is already small: today would then explain one part in a hundred of what
is left.

**"First" needs two things.** The price comes first only if it says something about the chain's
next day, and the chain is shown to say little about the price's next day. Not finding something
is not enough.

We [wrote the rules down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/does-the-price-move-first-or-the-chain/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/b8daa30c7d71fcdfef4158c7fb652668cc2105e9)
before we compared any day with the next. We expected that the chain would follow how far the price
travels.

```method
{"method": "says"}
```

```method
{"method": "named"}
```

```method
{"method": "pair"}
```

## The answer: open

Fourteen pairs, both ways round, make `#numbers.tests count` tests:

| Today says about the other's tomorrow | Tests |
|---|---|
| Something that matters | `#numbers.results.says_something count` |
| Little, and we could show it | `#numbers.results.says_little count` |
| Not clear | `#numbers.results.open count` |

By our rules the answer is open. But it is not empty: **no link to the next day was large enough
to matter.** The ones that are not clear could still be a little larger than they look. For the
strongest of them, the range that our test allows goes up to
`#numbers.how_far.each.bitcoin_moved.chain_about_price.high 2`.

We had expected that the chain follows how far the price travels. We could not confirm it.

### How far the price travels

```chart
{"chart": "nextday", "of": "how_far"}
```

**The link is mostly on the same day.** On days when the price travels far, more bitcoin moves,
more of the transactions are very large, and it costs more to send. These are the three marks on
the right of the figure, from about `#numbers.how_far.each.fee_rate.price_about_chain.same_day 1`
to about `#numbers.how_far.each.bitcoin_moved.price_about_chain.same_day 1`. That is not strong either.

**By the next day most of it is gone.** The highest is bitcoin moved, which says
`#numbers.how_far.each.bitcoin_moved.chain_about_price.r 2` about how far the price travels
tomorrow. The other way round it is
`#numbers.how_far.each.bitcoin_moved.price_about_chain.r 2`. The two are too close to say that
one comes first.

For transactions, splitting and addresses we could show that both ways are small.

### Which way the price goes

```chart
{"chart": "nextday", "of": "which_way"}
```

**This is our clearest result.** For all seven, we could show that the chain says little about
whether tomorrow's price goes up or down. Even on the same day there is almost no link.

The other way round, five of the seven are small too. For the fee rate and the number of
transactions it is not clear.

## Are the small links real?

**Some probably are.** For six of the `#numbers.tests count` tests, luck alone would hardly give
such a result, but the link is smaller than `#numbers.size 1`. Our rules had no name for that, so
these six count as "not clear". The largest is the one above, for bitcoin moved.

**A small link does not show who leads.** Imagine that some news excites people for a week. Then
the price travels far on all those days, and more bitcoin moves on all of them. One day of the
chain can then say a little about the next day of the price, although neither leads the other.

## What if the reaction takes longer?

We also looked at the average of the next seven days in place of the next day. This does not
decide anything. No link was much above `#numbers.size 1` there either.

## What this cannot tell you

- **Who is first within a day.** We have one value for each day. If the chain reacts in an hour,
  both are on the same day here. To see it, we would need the price and the chain by the hour.
- **What causes what.** The same news can move both.
- **What happens inside exchanges.** Most trading is there, and it is not written on the chain.
- **Small delays.** A payment is on the chain only when it is in a block, so the chain can look a
  little late.
- **Whether something else on the chain says more.** We tried seven measures, one at a time, and not
  several together.
