---
title: When did Bitcoin behave strangely?
date: 2027-01-02
status: published
summary: It is easy to take an event from the news and find something in the data that seems to fit. We go the other way. First we find the strangest moments of Bitcoin's market and chain, from our data alone, with the rules written down first.
question: When did Bitcoin's market and its chain behave most strangely, and did they do it at the same time?
answer: We found no sign that they did it at the same time. Of the 25 strangest moments of the market, only one falls within three days of one of the chain's 25, and luck alone would give one or two. Which days are on the market's list depends a lot on how we measure.
data: 711116fafa3245283f158f8d7e9fd956a96042e5
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Something happens in the world, and the price of Bitcoin moves. It is tempting to say that one
caused the other. But something happens in the world almost every day, so **a cause can be found for
any move, if we look for one.**

This article goes the other way. We asked our own data when Bitcoin behaved strangely, and we did not
look at any news. We did it twice: once for the **market**, where Bitcoin is traded, and once for the
**chain**, the public list of all payments made in bitcoin.

**Their strangest moments fall together no more often than by luck.** We took the `#numbers.limits.moments count` strangest
moments of each. Only `#numbers.found.matched count` moment of the market falls within
`#numbers.limits.near count` days of one of the chain. Luck alone would give about
`#numbers.found.luck 1`.

## What is a strange day?

**A strange day is one that is unusual for its time.** It need not be extreme. We look at six things:

| Side | What we look at |
|---|---|
| Market | How far the price travelled in the day, and how much bitcoin was traded on the Binance exchange |
| Chain | How much bitcoin moved, how many transactions there were, what a typical one paid in fees, and whether coins were merged or split |

Merging means that a payment puts many small coins together into fewer large ones.

Each value is compared with the same weekday in the `#numbers.limits.weeks count` weeks before it. Then
we ask how large the difference is, next to the differences of the last
`#numbers.limits.spread_days count` days. So a jump counts for more in a calm year than in a wild one.

```method
{"method": "unusual"}
```

For each side we then put its measures together into one number: how far the day is from an ordinary
day. We call it the **strangeness** of the day. It is also high when things that usually move together do
not: for example, when the price travels far and little is traded.

```method
{"method": "strangeness"}
```

Last, we take the days from the strangest down. Days less than `#numbers.limits.apart count` days apart
belong to the same **moment**, and only the strangest of them is on the list. We stop at
`#numbers.limits.moments count` moments.

```method
{"method": "moments"}
```

**The number `#numbers.limits.moments count` is our choice, and not a finding.** Any
`#numbers.days.n count` days have `#numbers.limits.moments count` strangest moments, even if nothing
special ever happened.

We [wrote the rules down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/when-did-bitcoin-behave-strangely/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/6fe30018dac38ab303991b3926bd30e7483b77b1)
before we ran this analysis. Some strange days of the market were already known to us from
[earlier](../is-there-a-hidden-force-behind-bitcoin/) [articles](../does-a-storm-in-the-market-start-suddenly/).

## Did both sides behave strangely at the same time?

No more than by luck. Here are both lists on one line of time:

```chart
{"chart": "moments"}
```

The one match is in December 2026: `#numbers.moments.market.2.day date` for the market, and
`#numbers.moments.chain.14.day date` for the chain.

**How do we know what luck gives?** We moved all the moments of the chain in time, by the same number of
days, and counted the matches again. We did this in `#numbers.found.moves count` ways. In
`#numbers.found.p percent 0` of them there were at least as many matches as in the real data. So one
match is nothing special.

```method
{"method": "together"}
```

If at least `#numbers.limits.together count` had matched, and luck could not explain it, we would have
said that the two sides are strange together.

**This does not say that the market and the chain have nothing to do with each other.** In
[another article](../does-the-price-move-first-or-the-chain/) we saw that they are linked on the same
day. That was about all days together. This one is only about the strangest, and a weak link between those
could stay hidden here.

## The list

The strangest moments come first, for each side by itself, so two days in one row have nothing to do with
each other. The last column says what stood out most on the chain. "Low" and "few" mean low and few
for that time:

| Market | Chain | On the chain |
|---|---|---|
| `#numbers.moments.market.0.day date` | `#numbers.moments.chain.0.day date` | low fees |
| `#numbers.moments.market.1.day date` | `#numbers.moments.chain.1.day date` | merging |
| `#numbers.moments.market.2.day date` | `#numbers.moments.chain.2.day date` | high fees |
| `#numbers.moments.market.3.day date` | `#numbers.moments.chain.3.day date` | merging |
| `#numbers.moments.market.4.day date` | `#numbers.moments.chain.4.day date` | few payments |
| `#numbers.moments.market.5.day date` | `#numbers.moments.chain.5.day date` | low fees |
| `#numbers.moments.market.6.day date` | `#numbers.moments.chain.6.day date` | few payments |
| `#numbers.moments.market.7.day date` | `#numbers.moments.chain.7.day date` | much moved |
| `#numbers.moments.market.8.day date` | `#numbers.moments.chain.8.day date` | merging |
| `#numbers.moments.market.9.day date` | `#numbers.moments.chain.9.day date` | merging |
| `#numbers.moments.market.10.day date` | `#numbers.moments.chain.10.day date` | low fees |
| `#numbers.moments.market.11.day date` | `#numbers.moments.chain.11.day date` | merging |
| `#numbers.moments.market.12.day date` | `#numbers.moments.chain.12.day date` | merging |
| `#numbers.moments.market.13.day date` | `#numbers.moments.chain.13.day date` | merging |
| `#numbers.moments.market.14.day date` | `#numbers.moments.chain.14.day date` | much moved |
| `#numbers.moments.market.15.day date` | `#numbers.moments.chain.15.day date` | merging |
| `#numbers.moments.market.16.day date` | `#numbers.moments.chain.16.day date` | merging |
| `#numbers.moments.market.17.day date` | `#numbers.moments.chain.17.day date` | low fees |
| `#numbers.moments.market.18.day date` | `#numbers.moments.chain.18.day date` | low fees |
| `#numbers.moments.market.19.day date` | `#numbers.moments.chain.19.day date` | much moved |
| `#numbers.moments.market.20.day date` | `#numbers.moments.chain.20.day date` | few payments |
| `#numbers.moments.market.21.day date` | `#numbers.moments.chain.21.day date` | much moved |
| `#numbers.moments.market.22.day date` | `#numbers.moments.chain.22.day date` | few payments |
| `#numbers.moments.market.23.day date` | `#numbers.moments.chain.23.day date` | high fees |
| `#numbers.moments.market.24.day date` | `#numbers.moments.chain.24.day date` | merging |

**On the market, the price distance always stood out most,** and it was always larger than usual. The
first moment, `#numbers.moments.market.0.day date`, is far ahead: its strangeness is
`#numbers.after_looking.market_first_over_second 1` times that of the second.

**But this comes mostly from how we measure.** By our measure, the price distance makes much larger jumps
than the amount traded, so it leads. We also tried it on another scale, where doubling always counts the same.
Then only `#numbers.after_the_review.range_as_a_ratio.same_days count` of the
`#numbers.limits.moments count` days of the market stay on the list, and the amount traded stands out in
`#numbers.after_the_review.range_as_a_ratio.traded_stands_out count` of the moments. The answer does not change: there are
`#numbers.after_the_review.range_as_a_ratio.matched count` matches, and luck gives
`#numbers.after_the_review.range_as_a_ratio.luck 1`. So read the market's list as **the days when the
price travelled unusually far**, and not as the only possible list of strange days.

**The chain is strange in several ways:**

| What stood out most | Moments |
|---|---|
| Many coins merged | `#numbers.after_looking.chain_kinds.more_merged count` |
| Fees lower than usual | `#numbers.after_looking.chain_kinds.less_fee_rate count` |
| Few payments (transactions) | `#numbers.after_looking.chain_kinds.less_transactions count` |
| Much bitcoin moved | `#numbers.after_looking.chain_kinds.more_moved count` |
| Fees higher than usual | `#numbers.after_looking.chain_kinds.more_fee_rate count` |

Of the `#numbers.after_looking.chain_kinds.more_merged count` moments with much merging,
`#numbers.after_looking.merging_on_sundays count` were Sundays. We noticed this only when the list was
there, so it is a hint and not a result.

**The moments with low fees are probably not separate events.** All of them are between
`#numbers.after_the_review.low_fees.first date` and `#numbers.after_the_review.low_fees.last date`. It
looks more like one slow change, with fees jumping between an old level and a new one. The chain also has
`#numbers.years.chain.2026 count` moments in 2026 and none in 2024.

## Would other choices change the answer?

We also tried four others for the matches. They do not count, because the answer belongs to the rules we wrote first:

| | Matches | By luck |
|---|---|---|
| At most 1 day apart | `#numbers.other_choices.within_1.matched count` | `#numbers.other_choices.within_1.luck 1` |
| At most 7 days apart | `#numbers.other_choices.within_7.matched count` | `#numbers.other_choices.within_7.luck 1` |
| 15 moments on each side | `#numbers.other_choices.moments_15.matched count` | `#numbers.other_choices.moments_15.luck 1` |
| 40 moments on each side | `#numbers.other_choices.moments_40.matched count` | `#numbers.other_choices.moments_40.luck 1` |

None of them finds more matches than luck easily gives.

## What is the list for?

The next step is to search for what happened on these days. That is another article, and it needs a
guard against the trap we began with.

So we also picked **`#numbers.ordinary_found count` ordinary days** at random. Each belongs to one strange
moment: it has the same weekday, it is from the same year, and on both sides it is in the calmer half of
all days. For five moments no day fitted these rules, and they will be left out of the comparison:
`#numbers.after_the_review.without_ordinary.0 date`, `#numbers.after_the_review.without_ordinary.1 date`,
`#numbers.after_the_review.without_ordinary.2 date`, `#numbers.after_the_review.without_ordinary.3 date` and
`#numbers.after_the_review.without_ordinary.4 date`.

**Both kinds will be searched in the same way, and whoever searches will not be told which is which.** If
the ordinary days have as many events as the strange ones, then we have no sign that the events explain
anything. If the strange days have more, that is still no proof: a large move makes news by itself. So
only events from before the move will count.

**The search can't be fully blind.** Some of these days are famous, and this page names all the strange
ones. The dates alone also give away `#numbers.after_the_review.told_by_dates_alone count` of them,
because ordinary days are never close to another day on the list. So whoever searches will get one date
at a time, and must not have read this article.

The list does not change from here on. It is in the
[results](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/when-did-bitcoin-behave-strangely/results.json)
of this article.

## What this cannot tell you

- **What caused anything.** We did not look.
- **That there was a cause.** Some days are strange by luck.
- **Which days were the most extreme.** A strange day is unusual for its time. On the
  [halving](https://en.wikipedia.org/wiki/Bitcoin#Mining) of
  `#numbers.after_looking.halving.day date` the fees were very high, and yet that day is only number
  `#numbers.after_looking.halving.rank count` for the chain. The fees had already been jumping for months.
- **When something changed and stayed so.** A new level soon becomes the usual one. The list can miss such
  a change, or show it as several moments.
- **Whether one side follows the other much later.** We looked only at moments at most a week apart, and only at the strangest
  day of each.
- **When the next strange day comes.** We find them by looking back.
