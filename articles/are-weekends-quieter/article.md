---
title: Are weekends quieter than the rest of the week?
date: 2026-12-30
status: published
summary: Everybody says that Bitcoin is quieter at the weekend. We measured by how much, and put the seven days in order, with the rules for the answer written down first.
question: Are Saturdays and Sundays quieter than Monday to Friday, and by how much?
answer: Partly. At weekends about a third less bitcoin moves, the price travels about a third less, and fees are about a quarter lower. The number of transactions was lower at weekends until 2022, but not after.
data: 5a5a5e239bd489af5b21e1d6f7f99597a92e7ee1
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Bitcoin never closes. There is no bell on Friday evening, and a payment on Sunday works
like one on Tuesday. **But is it used less at the weekend, and how much less?**

In most ways, yes. On a weekend day, `#numbers.measures.amount.less.size percent 0` less
bitcoin moves than on a weekday, and the price travels
`#numbers.measures.distance.less.size percent 0` less. Fees are
`#numbers.measures.fee_rate.less.size percent 0` lower. The number of transactions is the
surprise: it used to be lower at weekends, and in the later years it was not.

## What we compared

"Quiet" can mean several things, so we measured four:

- **Bitcoin moved:** how many bitcoins the day's transactions carried.
- **Fee rate:** what a place in a block cost. Half of the day's transactions paid this rate
  or less.
- **Price distance:** how far the price travelled, from the day's lowest to its highest.
- **Transactions:** how many there were.

**Every weekend is compared with the weekdays just before it.** So it does not matter that
Bitcoin grew over the years. We did this for `#numbers.weeks count` whole weeks, from
`#meta.first_day date` to `#meta.last_day date`, and took the average,
in a way that keeps one enormous day from deciding it.

We call a measure "quieter" if a weekend day has at most
`#numbers.limits.less percent 0` of what a weekday has, if luck is an unlikely reason, and if
weekends were lower in both halves of the period. The answer is "yes" if all four are
quieter, "no" if none is, and "partly" for anything between.

The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/are-weekends-quieter/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/f9adbe94ec827c0f1cc6e1ddb826cfbe6f9ababc)
before we ran this. For the price we already knew part of the answer:
[an earlier article](../can-the-size-of-a-move-be-predicted/) found fewer large days at
weekends.

```method
{"method": "weekend_against_weekdays"}
```

```method
{"method": "ratio"}
```

```method
{"method": "result"}
```

## The answer: partly

This is how much lower a weekend day is than a weekday. The range is where the true average
very probably is. It is a careful one, `#numbers.range_level percent 2` and not the usual 95%,
because we test four things:

| | Lower by | Range |
|---|---|---|
| Price distance | `#numbers.measures.distance.less.size percent 0` | `#numbers.measures.distance.less.from percent 0` to `#numbers.measures.distance.less.to percent 0` |
| Bitcoin moved | `#numbers.measures.amount.less.size percent 0` | `#numbers.measures.amount.less.from percent 0` to `#numbers.measures.amount.less.to percent 0` |
| Fee rate | `#numbers.measures.fee_rate.less.size percent 0` | `#numbers.measures.fee_rate.less.from percent 0` to `#numbers.measures.fee_rate.less.to percent 0` |
| Transactions | `#numbers.measures.transactions.less.size percent 0` | `#numbers.measures.transactions.less.from percent 0` to `#numbers.measures.transactions.less.to percent 0` |

**The first three are quieter.** The transactions are not, by our rules: on average they
were lower at weekends in one half of the period only. Their one figure mixes two different
times, so do not read it as how things are today. It is also smaller than the 10% we asked
for.

**This is an average, and not every weekend follows it.** Less bitcoin moved at the weekend
in `#numbers.measures.amount.how_often.share percent 0` of the weeks, so there it is almost a
rule. The price travelled less in `#numbers.measures.distance.how_often.share percent 0` of
them. Fees were lower in `#numbers.measures.fee_rate.how_often.share percent 0`, so in about
one week in five, waiting for the weekend did not make a payment cheaper.

## The seven days in order

The figure shows each day against the average of its own week.

```chart
{"chart": "weekdays"}
```

The table puts them in order. A `>` means that the first day is clearly busier than the next
one. A `=` means that the two are too close to tell apart, so their order may be luck:

| | From the busiest to the quietest |
|---|---|
| Bitcoin moved | Tue > Wed = Thu = Mon = Fri > Sat > Sun |
| Fee rate | Fri = Thu = Wed > Tue > Mon = Sat > Sun |
| Price distance | Mon = Wed = Thu = Fri = Tue > Sun > Sat |
| Transactions | Tue = Wed = Thu = Fri = Mon > Sat > Sun |

In a long row of `=`, the first and the last can still differ. For the price, Monday is
clearly busier than Tuesday.

**The quietest day is clear.** Over the whole period it is Sunday for the bitcoin moved and
the fees, and Saturday for the price. For the transactions it is Sunday too, but only because
of the earlier years. In the second half of the period, no day of theirs stands apart from the
next.

**The busiest day is mostly not.** Some day always comes first, even by luck. Only for the
bitcoin moved does the first day, Tuesday, clearly stand apart from the second. For the other
three, the first and the second are too close to say which is busier.

**Fees climb during the week.** They are low on Monday, higher on Tuesday, and higher again
from Wednesday to Friday. Monday and Saturday are too close to tell apart. So the cheap days
are Sunday first, and then Saturday and Monday.

```method
{"method": "days_in_order"}
```

## The weekends have changed

We split the weeks into two halves. The second starts on `#numbers.second_half_from date`.
This is what a weekend day had, as a share of a weekday. Here 100% means the same as a
weekday, and 80% means a fifth lower:

| | First half | Second half |
|---|---|---|
| Bitcoin moved | `#numbers.measures.amount.halves.first.ratio percent 0` | `#numbers.measures.amount.halves.second.ratio percent 0` |
| Fee rate | `#numbers.measures.fee_rate.halves.first.ratio percent 0` | `#numbers.measures.fee_rate.halves.second.ratio percent 0` |
| Price distance | `#numbers.measures.distance.halves.first.ratio percent 0` | `#numbers.measures.distance.halves.second.ratio percent 0` |
| Transactions | `#numbers.measures.transactions.halves.first.ratio percent 0` | `#numbers.measures.transactions.halves.second.ratio percent 0` |

**The transactions no longer rest at the weekend.** In the second half we found no clear
difference between a weekend day and a weekday. The result
depends on the period, and so the answer is "partly" and not "yes".

**The price rests more than before.** Its weekends were already quieter in the first half,
and in the second half much more so.

After we saw this, we also computed a range for each half and the order of its days, and
looked at each year. This is not a part of the answer, but it shows when things changed.
Below 100%, the weekend was lower:

| Year | Price distance | Transactions |
|---|---|---|
| 2017 | `#numbers.measures.distance.years.2017.ratio percent 0` | `#numbers.measures.transactions.years.2017.ratio percent 0` |
| 2018 | `#numbers.measures.distance.years.2018.ratio percent 0` | `#numbers.measures.transactions.years.2018.ratio percent 0` |
| 2019 | `#numbers.measures.distance.years.2019.ratio percent 0` | `#numbers.measures.transactions.years.2019.ratio percent 0` |
| 2020 | `#numbers.measures.distance.years.2020.ratio percent 0` | `#numbers.measures.transactions.years.2020.ratio percent 0` |
| 2021 | `#numbers.measures.distance.years.2021.ratio percent 0` | `#numbers.measures.transactions.years.2021.ratio percent 0` |
| 2022 | `#numbers.measures.distance.years.2022.ratio percent 0` | `#numbers.measures.transactions.years.2022.ratio percent 0` |
| 2023 | `#numbers.measures.distance.years.2023.ratio percent 0` | `#numbers.measures.transactions.years.2023.ratio percent 0` |
| 2024 | `#numbers.measures.distance.years.2024.ratio percent 0` | `#numbers.measures.transactions.years.2024.ratio percent 0` |
| 2025 | `#numbers.measures.distance.years.2025.ratio percent 0` | `#numbers.measures.transactions.years.2025.ratio percent 0` |
| 2026 | `#numbers.measures.distance.years.2026.ratio percent 0` | `#numbers.measures.transactions.years.2026.ratio percent 0` |

The first year has only its last months. **For the transactions, 2023 was the first year when
weekends were not lower.** In 2024 and 2026 they even had clearly more transactions than the
weekdays. One year has few weeks, so a small difference between two years can be luck.

The fee rate went up and down over the years. So did the bitcoin moved, but its weekends
were somewhat quieter in the second half. Their yearly figures are in the
[results](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/are-weekends-quieter/results.json).

## How sure is this?

**The three "quieter" results are far from the limit.** Even the
low end of each range is about twice the 10% we asked for, or more.

**The method rarely finds a weekend that is not there.** We shuffled the days inside every
week `#numbers.measures.amount.shuffled.times count` times, so that no day was special. The
method still saw a difference in `#numbers.measures.amount.shuffled.share percent 1` to
`#numbers.measures.fee_rate.shuffled.share percent 1` of the tries, depending on the measure.
By design, a false alarm should come a little more than once in a hundred tries, so this is
close to what we expect.

**A day here is a UTC day.** In New York, the first hours of a UTC Monday are still Sunday
evening. A weekend counted in local time could look different.

## What this cannot tell you

- **Why.** Offices, banks and exchanges that rest at the weekend would all look the same
  here. We also cannot say why the transactions changed.
- **How many people.** We count transactions, and one transaction can pay hundreds of people.
- **How much was really paid.** The bitcoin moved includes the change that comes back to the
  sender.
- **What next Sunday's fee will be.** An average over many years does not promise anything
  about one day.
- **What other markets do.** The price is from one exchange, Binance.
