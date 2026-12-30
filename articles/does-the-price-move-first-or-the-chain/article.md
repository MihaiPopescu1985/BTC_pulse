---
title: Does the price move first, or the chain?
date: 2026-12-30
status: published
summary: Bitcoin's own records show how much is sent, what it costs and who holds it. We measured whether they change before the price moves or after it, with the rules for the answer written down first.
question: When the Bitcoin network changes, does the price move after it, or has it already moved before?
answer: We could not show that either comes first. Nothing we measured on the network said much about which way the price goes the next day. For how far it goes, no link we measured to the next day was large enough to matter, but for some we could not rule it out.
data: 6a3ed7e065be6a20989f310e51f31bf4a880fc28
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Every bitcoin payment is written in a public record, the chain. So people watch it: when a lot
of bitcoin moves, they expect the price to move next. **But maybe it is the other way round, and
the chain only reacts to the price.**

We checked `#numbers.judged.days count` days, from `#numbers.judged.first date` to
`#numbers.judged.last date`. **We could not show that either comes first.** The strongest links are
on the same day, and only with how far the price travels. And nothing we measured on the chain said
much about which way the price would go the next day.

## What did we compare?

**Two things about the price of a day:** how far it travelled, from its lowest to its highest,
and which way it went, and by how much.

**Seven things about the chain:**

- **Bitcoin moved:** how much was sent.
- **Transactions:** how many there were.
- **Very large ones:** what share of them moved 1000 bitcoin or more.
- **Fee rate:** what it cost to send.
- **Splitting:** whether coins were split into more coins or merged into fewer.
- **Largest holders:** whether the share held by addresses with 1000 bitcoin or more grew or shrank.
- **Addresses:** whether more addresses held bitcoin.

For each pair we asked twice. Does today's price say something about tomorrow on the chain?
And does today on the chain say something about tomorrow's price?

## How do we know that a day says something new?

**We take out what was known already.** Weekends are [quieter](../are-weekends-quieter/), and a
wild day is often followed by another. So we do it in two steps:

1. We compare each day with its own last month. Only "which way the price goes" skips this step.
2. We take out what the day of the week, and the last seven days of the thing we want to know
   about, already say about tomorrow.

We look only at what is left. And we use only the order of the days, from the lowest to the
highest, so that a few extreme days do not decide.

```method
{"method": "known_before"}
```

```method
{"method": "left_of"}
```

**Then we measure the link.** At 0, a higher value today does not go with a higher or a lower one
tomorrow. At 1, or at −1, they always go together. We decided that a link matters from
`#numbers.size 1`. That is already small: today would then explain one part in a hundred of what
is left.

**Each link comes with a range:** the values that the true link could reasonably have. It gives one
of three results:

- **It matters:** the link is `#numbers.size 1` or more, luck alone would hardly give it, and it
  points the same way in both halves of the period.
- **It is small:** the whole range is below `#numbers.size 1`, in both directions.
- **Not clear:** anything else.

**"First" needs two things.** The price comes first only if what it says about the chain's next day
matters, and what the chain says about the price's next day is shown to be small. Not finding
something is not enough.

We [wrote the rules down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/does-the-price-move-first-or-the-chain/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/b8daa30c7d71fcdfef4158c7fb652668cc2105e9)
before we compared any day with the next. We expected that the chain would follow how far the price
travels, and that nothing would say which way it goes.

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
| It matters | `#numbers.results.says_something count` |
| It is small | `#numbers.results.says_little count` |
| Not clear | `#numbers.results.open count` |

By our rules the answer is open, both for how far the price travels and for which way it goes.
**No link that we measured to the next day reached `#numbers.size 1`.** But for the ones that are not
clear, the true link could be above it. For the strongest of them, the range goes up to
`#numbers.how_far.each.bitcoin_moved.chain_about_price.high 2`.

So we could not confirm that the chain follows how far the price travels.

### How far the price travels

```chart
{"chart": "nextday", "of": "how_far"}
```

**The link is mostly on the same day.** On days when the price travels far, more bitcoin moves,
more of the transactions are very large, and it costs more to send. These are the three
same-day marks furthest to the right, from about `#numbers.how_far.each.fee_rate.price_about_chain.same_day 1`
to about `#numbers.how_far.each.bitcoin_moved.price_about_chain.same_day 1`. That is not strong
either. By our rules the same day does not count for the answer. We show it to compare.

```method
{"method": "beside"}
```

**By the next day it is weaker.** For bitcoin moved and for very large transactions, less than half
is left. This is what we found for the next day:

- **Bitcoin moved:** not clear, both ways. It says
  `#numbers.how_far.each.bitcoin_moved.chain_about_price.r 2` about how far the price travels
  tomorrow, and the other way round it is
  `#numbers.how_far.each.bitcoin_moved.price_about_chain.r 2`.
- **Very large ones:** not clear, both ways.
- **Fee rate:** what it says about the price is small. What the price says about it is not clear.
- **Largest holders:** what the price says about them is small. What they say about the price is not
  clear.
- **Transactions, splitting and addresses:** small, both ways.

### Which way the price goes

```chart
{"chart": "nextday", "of": "which_way"}
```

**This is our clearest result.** For all seven, we could show that what the chain says about
which way the price goes tomorrow is small. Even on the same day there is almost no link.

The other way round, five of the seven are small too. For the fee rate and the number of
transactions it is not clear.

## Are the small links real?

**Some probably are.** For six of the `#numbers.tests count` tests, luck alone would hardly give such
a result, even after so many tries. But each of these links is smaller than `#numbers.size 1`. Our
rules had no name for that, so these six count as "not clear". Four of them are the price saying
something about the chain, and two are the other way round.

**A small link does not show who leads.** Imagine that some news excites people for a week. Then
the price travels far on all those days, and more bitcoin moves on all of them. One day of the
chain can then say a little about the next day of the price, although neither leads the other.

## What if the reaction takes longer?

We also looked at the average of the next seven days in place of the next day. By our
rules this does not count for the answer either.

**One link reached `#numbers.size 1`.** Bitcoin moved says
`#numbers.how_far.each.bitcoin_moved.chain_about_price.next_seven_days 2` about how far the price
travels in the next seven days. The other way round it is
`#numbers.how_far.each.bitcoin_moved.price_about_chain.next_seven_days 2`.

This does not show that the chain leads. It is the largest of `#numbers.tests count`, and we did not
check whether luck could give it. And something that moves both, like the news above, can do this
too.

## What this cannot tell you

- **Who is first within a day.** We have one value for each day. If the chain reacts in an hour,
  both are on the same day here. To see it, we would need the price and the chain by the hour.
- **What causes what.** The same news can move both.
- **What happens inside exchanges.** Most trading is there, and it is not written on the chain.
- **Small delays.** A payment is on the chain only when it is in a block, so the chain can look a
  little late.
- **Whether something else on the chain says more.** We tried seven measures, one at a time, and not
  several together.
- **What the most unusual days do.** We looked at all days together, and not at those alone.
- **Links as weak as our limit.** On
  [made-up data](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/does-the-price-move-first-or-the-chain/QUESTION.md#what-the-rules-do-on-made-up-series),
  our rules missed a link of `#numbers.size 1` more often than they found it.
- **Whether anybody can earn from it.** That has [its own rules](../what-counts-as-predicting-the-price/).
