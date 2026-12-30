---
title: Do indicators repeat each other?
date: 2026-12-30
status: draft
summary: A chart can show dozens of indicators, and several may say the same thing in other words. We measured which of ours do, with the rules for the answer written down first.
question: Do any of the indicators on this site tell the same story as another one?
answer: Among the twenty we chose, none repeats another, but two pairs are close. Of the 55 older ones that the site still offers, about half repeat something we already have.
data: 633704af066ea54edbbf883b66e349363d9a9450
written: Claude Opus 5.6
---

A charting tool can show dozens of indicators about the same price. When five of them agree,
it looks like strong evidence. **But what if the five are one measurement with five names?**

So we checked our own. We chose `#numbers.twenty.count count` indicators for this site, each
with its own question, such as "How wild are the days lately?". **None of them repeats
another, but two pairs are close.** The site also still offers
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
new, if a few others together give it. So we also tried to calculate each one from all the
others.

The two limits are our choice. We
[wrote them down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/do-indicators-repeat-each-other/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/335048665036f71c433fd74a04171f719df9d751)
before we measured anything.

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
are. The bars in the stronger colour are the close pairs.

```chart
{"chart": "pairs"}
```

**Most pairs have almost nothing in common that lasts through both halves.** None is the same story, and none of the twenty can
be calculated from the others well enough to be left out.

These are the two close pairs:

**Today's change, and how many days in a row the price has gone the same way**
(`#numbers.twenty.each.r1.alike 2`). This is easy to understand. If the price rose today, then
the row of days is a row of rises.

**The change over 30 days, and whether the falls are wilder than the rises**
(`#numbers.twenty.each.change_30.alike 2`). These two go opposite ways: when the price has gone
up, the falls look small. This one surprised us. "Are the falls wilder than the rises?" sounds
like a question about how the price moves. **To a large part, it only says that the price has
been falling.**

An older indicator shows it even better. `TS_20` measures how strongly the price went up or down
in 20 days. It is so close to the falls indicator, at
`#numbers.older.each.TS_20.alike.lowest 2`, that by our rules the two are the same story.

We keep both indicators of each pair, because each answers its own question. But when the two
agree, count them as a bit more than one piece of evidence, and not as two.

## The older ones: about half repeat

We compared each of the `#numbers.older.count count` older indicators with the twenty, and with
the plain data that the site draws, such as how much was traded.

| Result | How many |
|---|---|
| Repeats one of them | `#numbers.older.repeats_one count` |
| Can be calculated from several | `#numbers.older.repeats_several count` |
| Close to one | `#numbers.older.close count` |
| Something else | `#numbers.older.something_else count` |

**Five are plain copies.** They are the same data with another name, or on another scale.

**Different formulas can measure the same thing.** `parkinson_vol` looks at the highest and
lowest price of each day. Our own measure of how wild the days are looks only at the last price
of each day. Still, the two are `#numbers.older.each.parkinson_vol.alike.lowest 2` alike.

**The same formula can measure different things.** Does the price go straight, or back and
forth? Over 21 days and over 50 days the answers are only
`#numbers.older.each.ER_50.alike.lowest 2` alike. We had expected these to be nearly the same,
and we were wrong.

**Some partly follow the calendar.** `ONCHAIN_AMOUNT_PCT` compares the bitcoin moved in a day
with the day before. Weekends are [quieter](../are-weekends-quieter/), so it falls and rises
every week. The day of the week alone explains
`#numbers.day_of_the_week.ONCHAIN_AMOUNT_PCT percent 0` of how it moves.

The indicators that repeat will leave the list on this site. The others do not stay just because
they are different. Each still needs a question that it answers.

```method
{"method": "result_of_older"}
```

## How sure is this?

**A limit can separate two that are almost the same.** `parkinson_vol` repeats, at
`#numbers.older.each.parkinson_vol.alike.lowest 3`. `garman_klass_vol`, which measures almost
the same thing, is only close, at
`#numbers.older.each.garman_klass_vol.alike.lowest 3`. With other limits, the counts in the
table would be different.

**Slow indicators can be more alike than they look here.** We tried our rules on made-up series
first. They never found a repeat where there was none. But for indicators that change slowly,
such as the change over 200 days, they often said "close" where "the same" was right.

**Seven years is not long.** The two halves meet on `#numbers.judged.second_half_from date`.
Two indicators that went together in both may still part later.

## What this cannot tell you

- **Which indicator is useful.** We did not ask what the price did next. An indicator that is
  unlike all the others can still be worthless.
- **Whether two are related in a more complicated way.** We only see the simple kind, where one
  goes up when the other goes up, or down.
- **Whether one follows the other later.** We compared the same days only.
- **Anything about indicators we do not have.** There are many more.
