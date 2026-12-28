---
title: Is splitting and merging coins related to the fees?
date: 2026-12-28
status: published
summary: Merging coins costs least when fees are low. We checked ten years of weeks to see whether it follows the fee, with the rules for the answer written down first.
question: When it is cheaper to use Bitcoin, do people merge more of their coins?
answer: No relation found from one week to the next. Cheap weeks did have more merging than expensive ones, but that count was not the test and does not settle it.
data: dafff30ca1da870dc2bc5322175e3bda7ccc3937
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

A bitcoin [coin](https://en.wikipedia.org/wiki/Unspent_transaction_output) works like a banknote that can have any value. A payment uses up
whole coins and creates new ones.

Paying with one coin often leaves two: one for the person you paid, and one that
comes back to you as change. That is **splitting**. Sending five small coins to
yourself as one is **merging**. The amount of bitcoin stays the same, apart from
the fee. Only the number of pieces changes.

The fee depends on the size of a transaction, and every coin it uses makes it
bigger. So merging many small coins costs least when fees are low. **Do people
wait for that?**

In short: we found no clear relation from one week to the next.

## How we checked

We compared `#numbers.weeks count` whole weeks, from `#meta.first_day date` to
`#meta.last_day date`. For each week we took two things:

- **The fee:** what a typical transaction paid for its size. This is the
  [median](https://en.wikipedia.org/wiki/Median): half of a day's transactions paid that much or less. For
  the week, we took the middle one of its seven days.
- **Splitting or merging:** how many coins were created for every coin used up.

Then we looked at how each one changed from one week to the next. If people
react to the fee, a week that gets cheaper should also move towards merging.

We looked at changes because two things that drift over ten years can [look
related when they are not](https://en.wikipedia.org/wiki/Spurious_relationship). We used whole weeks because fees and activity both
follow the days of the week, which has the same effect.

We could also have looked for a reaction some weeks later. We did not.

The [rules for the answer](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/is-splitting-and-merging-related-to-the-fees/QUESTION.md) were [written down and
saved](https://en.wikipedia.org/wiki/Preregistration_(science)) before we calculated anything.

```method
{"method": "weekly"}
```

## The answer: no relation found

The result is one number, a [correlation](https://en.wikipedia.org/wiki/Correlation). At 1 the two always
move together, at 0 there is no relation, and at −1 they always move in opposite
directions. We compared the order of the changes, from smallest to largest, and
not their exact size, so that a few extreme weeks could not decide the result.
This is called [Spearman's correlation](https://en.wikipedia.org/wiki/Spearman%27s_rank_correlation_coefficient).

It came out at **`#numbers.correlation.r 2`**, and the range around it goes from
`#numbers.correlation.low 2` to `#numbers.correlation.high 2`. The range, a 95%
[confidence interval](https://en.wikipedia.org/wiki/Confidence_interval), shows which values fit the data
reasonably well. It allows for the fact that neighbouring weeks are not
independent. It includes zero, so we cannot tell this result from no relation at all.

It is close, though: zero is only just inside. But even if there is a relation,
it looks small. Before starting, we chose `#numbers.matters 1` as the point where
a relation begins to matter, and the range ends just above it.

The result was `#numbers.halves.first 2` in the first half of the period and
`#numbers.halves.second 2` in the second. We did not test whether that difference
is more than chance.

```method
{"method": "rank_slopes"}
```

```method
{"method": "measure"}
```

```method
{"method": "answer"}
```

## A simpler count does show a difference

We also counted something simpler. We called a week cheap if its fee was in the
lowest fifth compared with the year before it, and expensive if it was in the
highest fifth. Then we counted the weeks when more coins were used up (spent)
than created.

The count starts in 2018, because the first year is only there to compare with.
The groups are not equal, because each week is compared with its own past year.

```chart
{"chart": "shares"}
```

There was more merging than splitting in
`#numbers.counts.cheap.share percent 0` of the cheap weeks, and in
`#numbers.counts.expensive.share percent 0` of the expensive ones. That is a big
difference, and it is what you would expect if people did wait for low fees.

It does not change the answer, for two reasons:

- **It was not the test.** We said beforehand that this count would be reported
  and would not decide anything. Choosing it now, because it looks better, would
  be choosing the answer.
- **Weeks are not separate from each other.** Fees can stay low for months. Many
  cheap weeks in a row may really be one cheap period, and something else that
  happened in that period could explain the merging.

Both results can be true. People may not react to this week's fee, and still
merge more during a long cheap period. Our test compares each week only with the
one before it, so it cannot see that. It would take another article, with its own
rules written first.

```method
{"method": "cheap_and_expensive"}
```

## Two more checks

**Busy weeks.** How busy a week is could affect both the fee and the splitting, so
we looked at the fee and the number of transactions together. Splitting followed the number of
transactions more closely, at `#numbers.busy.transactions.slope 2` on a similar
scale. The fee's own
part was `#numbers.busy.fee.slope 2`, with a range from
`#numbers.busy.fee.low 2` to `#numbers.busy.fee.high 2`. Here zero is just
outside, but the number is still small.

**Unrelated weeks.** We moved the fees by half a year or more, so that no week was
compared with its own fee, and did the same calculation
`#numbers.unrelated.shifts count` times. `#numbers.unrelated.as_large count` of
them gave a result at least as large as the real one, in either direction. So the
real result is larger than almost all of these accidental ones, but not all.

Both checks leave room for a weak relation. Neither shows one that matters.

```method
{"method": "unrelated"}
```

## What this does not tell us

- **Whether fees cause anything.** Even a strong relation [would not show
  that](https://en.wikipedia.org/wiki/Correlation_does_not_imply_causation).
- **Whether people wait for months.** Somebody who does is seen only in the week
  they act.
- **What people do.** We count coins, not people. One company can merge thousands
  of coins in an hour.
- **What gave us the idea.** We asked this question because fees were low and
  merging was high in December 2026. That is a reason to ask, not evidence, and
  those few weeks are part of the data here.

## How to check this

The data are three daily files, counted from the blocks of our own Bitcoin node:
[fees](https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html#daily_fees), [coins](https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html#daily_coins) and
[transactions](https://mihaipopescu1985.github.io/BTC_pulse/viewer/catalog.html#daily_tx_size). These are
[the exact files we used](https://github.com/MihaiPopescu1985/BTC_pulse/tree/dafff30ca1da870dc2bc5322175e3bda7ccc3937/datasets).

Every measured number here comes from [`results.json`](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/is-splitting-and-merging-related-to-the-fees/results.json). It was
written by [`analysis.py`](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/is-splitting-and-merging-related-to-the-fees/analysis.py), and the folds above show parts of
that file. You can also see [the fees and the coins for the same
period](index.html?charts=fees,coins&from=2017-01-02&to=2026-12-20) on the
dashboard.
