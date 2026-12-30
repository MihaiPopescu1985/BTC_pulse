---
title: Do indicators repeat each other?
date: 2026-12-30
status: published
summary: A chart can show dozens of indicators, and several may say the same thing in other words. We measured which of ours do, with the rules for the answer written down first.
question: Do any of the indicators on this site tell the same story as another one?
answer: Among the twenty we chose, none repeats another by our rules, but two pairs are close, and one of them would be the same story if both looked at the same number of days. Of the 55 older ones that the site still offers, about half repeat something we already have.
data: 633704af066ea54edbbf883b66e349363d9a9450
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

A charting tool can show dozens of indicators about the same price. When five of them agree,
it looks like strong evidence. **But what if the five are one measurement with five names?**

So we checked our own. We chose `#numbers.twenty.count count` indicators for this site, each
with its own question, such as "How wild are the days lately?". **By our rules, none of them
repeats another, but two pairs are close.** One of the two is closer than it looks. The site also still offers
`#numbers.older.count count` older ones, and about half of those repeat something.

## When do two indicators tell the same story?

**First, we compare each value with its own past year.** Is today's value high or low for this
indicator? We count on how many of the 365 days before it was lower. Without this, two things
that both grew over the years would look alike, even with nothing else in common.

**Then we measure how alike two indicators are**, with their
[correlation](https://en.wikipedia.org/wiki/Correlation). At 1 they always move together. At 0
they have nothing in common that this can see. If one is always high when the other is low, that
is the same story too, so we ignore the sign.

We used `#numbers.judged.days count` days, from `#numbers.judged.first date` to
`#numbers.judged.last date`. We measured three times: on all the days, on the first half and on
the second half. The lowest of the three counts.

| How alike | We call it |
|---|---|
| `#numbers.limits.same 1` or more | The same story |
| `#numbers.limits.close 1` to `#numbers.limits.same 1` | Close |
| Less | Different |

**One more check.** An indicator can be different from every other one and still say nothing
new, if a few others together give it. So we also tried to estimate each of the twenty from the
other nineteen, and each older one from the twenty. We found a formula in one half of the days
and tried it in the other half. A score of 1 means a perfect copy, and
`#numbers.limits.made 2` or more counts as a repeat.

The limits are our choice. We
[wrote them down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/do-indicators-repeat-each-other/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/335048665036f71c433fd74a04171f719df9d751)
before we ran this. We had already made one quick count of the older price indicators, and it
suggested that many repeat. It did not say which.

```method
{"method": "shares"}
```

```method
{"method": "alike"}
```

```method
{"method": "made_from"}
```

## The twenty: no repeats

Twenty indicators make `#numbers.twenty.pairs count` pairs. The figure shows how alike they
are. The bar in the stronger colour holds the close pairs.

```chart
{"chart": "pairs"}
```

**Most pairs have almost nothing in common that this method can see.** None is the same story,
and none of the twenty can be estimated well enough from the others to be left out.

These are the two close pairs:

**Today's change, and how many days in a row the price has gone the same way**
(`#numbers.twenty.each.r1.alike 2`). This is easy to understand. If the price rose today, then
the row of days is a row of rises.

**The change over 30 days, and whether the falls are wilder than the rises**
(`#numbers.twenty.each.change_30.alike 2`). These two go opposite ways: when the price has gone
up, the falls look small. This one surprised us. "Are the falls wilder than the rises?" sounds
like a question about how the price moves. **Mostly, it says that the price has been
falling.**

The two even look at different numbers of days: 30 for the change, and 21 for the falls. The
review of this article asked what happens when both look at 21. They are then
`#numbers.after_the_review.falls_and_change_over_21_days.lowest 2` alike, which is the same
story. So this pair passes our rules only because the two look at different numbers of days.

By our rules we keep both indicators of each pair. But when the two agree, do not count them as
two separate pieces of evidence.

## The older ones: about half repeat

We compared each of the `#numbers.older.count count` older indicators with the twenty, and with
the plain data that the site draws, such as how much was traded.

| Result | How many |
|---|---|
| Repeats one of them | `#numbers.older.repeats_one count` |
| Can be estimated well from the twenty together | `#numbers.older.repeats_several count` |
| Close to one | `#numbers.older.close count` |
| Something else | `#numbers.older.something_else count` |

**Some of this was built in.** Five are plain copies: the same data with another name, or on
another scale. Four more are our own indicators over 20 or 50 days in place of 21 or 49.

This is what repeats what. A (+) marks an older one that repeats several of the
twenty together, and it stands beside the one it is most like.

- **Change of the day:** `candle_body`, `body_to_range_ratio`, `close_in_range` (+).
- **Days in a row:** `run_length_up`, `run_length_down`, `run_magnitude_up` (+),
  `run_magnitude_down` (+).
- **Change over 30 days:** `dist_from_mean_vol_units`.
- **Change over 200 days:** `TS_200`, `RVR_200`.
- **Falls against rises:** `TS_20`, `RVR_20`.
- **How wild the days are:** `vol_20`, `ewma_vol`, `parkinson_vol`, `upside_semi_vol` (+),
  `downside_semi_vol` (+).
- **Straight, or back and forth:** `ER_20`.
- **How often it turns:** `switch_rate_50`.
- **Traded against usual:** `relative_volume_20`.
- **Traded in a day:** `volume_log1p`, `volume_z`.
- **Bitcoin moved in a day:** `ONCHAIN_AMOUNT_TOTAL`, `ONCHAIN_AMOUNT_LOG`.
- **Large transactions:** `ONCHAIN_TX_WHALE`, `ONCHAIN_TX_MID`.

**We expected more.** Before we measured, we thought that
`#numbers.after_the_review.drafted_to_repeat count` of the older ones would repeat another one.
Of those, `#numbers.after_the_review.drafted_and_did_not count` did not.

**Different formulas can measure the same thing.** `parkinson_vol` looks at the highest and
lowest price of each day. Our own measure of how wild the days are looks only at the last price
of each day. Still, the two are `#numbers.older.each.parkinson_vol.alike.lowest 2` alike.

**The same formula can measure different things.** Does the price go straight, or back and
forth? Over 21 days and over 50 days the answers are only
`#numbers.older.each.ER_50.alike.lowest 2` alike. This is one of those we were wrong about.

**Some partly follow the calendar.** `ONCHAIN_AMOUNT_PCT` compares the bitcoin moved in a day
with the day before. Weekends are [quieter](../are-weekends-quieter/), so it falls and rises
every week. The day of the week alone explains
`#numbers.day_of_the_week.ONCHAIN_AMOUNT_PCT percent 0` of how it moves. For
`ONCHAIN_WHALE_TX_PCT` and `ONCHAIN_DOM_PCT`, which do the same with transactions, it is
`#numbers.day_of_the_week.ONCHAIN_WHALE_TX_PCT percent 0` for each.

The indicators that repeat will leave the list on this site. The others do not stay just because
they are different. Each still needs a question that it answers.

```method
{"method": "result_of_older"}
```

## How sure is this?

**A limit can separate two that are almost the same.** `parkinson_vol` repeats, at
`#numbers.older.each.parkinson_vol.alike.lowest 3`. `garman_klass_vol` is only close, at
`#numbers.older.each.garman_klass_vol.alike.lowest 3`. Yet these two are
`#numbers.after_the_review.parkinson_and_garman_klass.lowest 2` alike. With the limit at 0.88 in
place of `#numbers.limits.same 1`, `#numbers.after_the_review.repeats_at.limit_88 count` older
ones would repeat, and with 0.92 it would be
`#numbers.after_the_review.repeats_at.limit_92 count`.

**Slow indicators can be more alike than they look here.** We tried our rules on made-up series
first. When two had nothing to do with each other, the rules never called them alike. But for
series as slow as the change over 200 days, they often said "close" where "the same" was right.
So a slow pair among our twenty may be closer than we say.

**The past year does not decide it.** For the two close pairs we also compared the values as they
are, without their past year. The result is almost the same:
`#numbers.twenty.alike.0.values_alike 2` and `#numbers.twenty.alike.1.values_alike 2`.

**Seven years is not long.** The two halves meet on `#numbers.judged.second_half_from date`. One older indicator, `volume_z`, begins
later and has a year less.
Two indicators that went together in both may still part later.

## What this cannot tell you

- **Which indicator is useful.** We did not ask what the price did next. An indicator that is
  unlike all the others can still be worthless.
- **How many different stories the older ones tell.** We compared them with the twenty and with
  the plain data. Among the `#numbers.after_the_review.older_not_repeating count` that do not
  repeat those, some repeat each other: `RVR_50` and `TS_50` are the same number on another scale.
- **Whether two are related in a more complicated way.** We only see the simple kind, where one
  goes up when the other goes up, or down.
- **Whether one follows the other later.** We compared the same days only.
- **Anything about indicators we do not have.** There are many more.
