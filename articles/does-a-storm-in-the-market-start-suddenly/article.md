---
title: Does a storm in the market start suddenly?
date: 2026-12-31
status: draft
summary: In some weeks the price of Bitcoin travels far and a lot is traded, and then it calms down. We measured whether such storms come at once or build up, with the rules for the answer written down first.
question: Do wild times in the Bitcoin market start suddenly and fade slowly, or do they build up first?
answer: Undecided, but close. The week after the strongest day is usually stronger than the week before it, and luck would hardly give that. The difference was just below the limit we had set, so we cannot call it a clearly sudden start.
data: 711116fafa3245283f158f8d7e9fd956a96042e5
written: Claude Opus 5.6
---

Real storms are not all alike. Some arrive in minutes, and the wind takes days to calm down. Others
grow for a long time, and then stop. **What about the storms in the Bitcoin market?**

We looked at `#numbers.found.storms count` storms in about nine years. **Usually the week after the
strongest day is wilder than the week before it.** That fits a sudden start and a slower end. But the
difference was just below the limit we had set before looking. So by our rules the answer is
**undecided**.

## What is a storm?

In [another article](../is-there-a-hidden-force-behind-bitcoin/) we saw that the price travels far and
a lot is traded on the same days, and that such days come together. We called these times storms.

**We give every day a strength from 0 to 100.** It is the average of two things: how far the price
travelled that day, and how much bitcoin was traded on the Binance exchange. Each is compared with the
same weekday in the six weeks before and the six weeks after, because
[weekends are quieter](../are-weekends-quieter/) and the market changes over the years. An ordinary day
is near 50.

```method
{"method": "strengths"}
```

**The peak of a storm** is a day with a strength of `#numbers.limits.from count` or more that is also
the strongest of the `#numbers.limits.apart count` days before it and the
`#numbers.limits.apart count` days after it.

```method
{"method": "peaks"}
```

A storm here can be a rise or a fall of the price. We do not look at which.

## How do we compare the two sides?

For each storm we take the average strength of the seven days after the peak, and subtract the average
of the seven days before it. Above zero, the week after was the stronger one. Then we take the middle
one of all these differences: half of the storms are above it, and half below.

```method
{"method": "differences"}
```

To say that storms **start suddenly and fade slowly**, we asked for three things:

- the difference is `#numbers.limits.matters count` points or more;
- it points the same way up to 2022 and from 2023 on;
- luck would hardly give it.

If the week before were stronger by as much, storms would build up and end quickly. We
[wrote the rules down](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/does-a-storm-in-the-market-start-suddenly/QUESTION.md)
and [saved them](https://github.com/MihaiPopescu1985/BTC_pulse/commit/1084862601449754612eba0530a5186fe0d56bc6)
before we measured anything. We expected a sudden start, because that is what is usually said of other
markets.

## The answer: undecided, but close

"Points" are the week after the peak, less the week before it:

| | Storms | Points | Week after stronger |
|---|---|---|---|
| All | `#numbers.found.storms count` | `#numbers.found.median 1` | `#numbers.found.after_is_stronger percent 0` |
| Up to 2022 | `#numbers.found.earlier.storms count` | `#numbers.found.earlier.median 1` | `#numbers.found.earlier.after_is_stronger percent 0` |
| From 2023 on | `#numbers.found.later.storms count` | `#numbers.found.later.median 1` | `#numbers.found.later.after_is_stronger percent 0` |

**We asked for `#numbers.limits.matters count` points and found `#numbers.found.median 1`.** The other
two conditions are met. Both periods point the same way, and if the two sides were really alike, luck
would give a difference this clear only `#numbers.found.p percent 2` of the time.

So there is very probably a difference. **What we do not know is whether it is as large as we asked.**
With these storms, the true value could reasonably be anywhere from `#numbers.found.low 1` to
`#numbers.found.high 1` points.

We could have moved the limit a little and written "yes". But a limit that moves after we see the result
is not a limit.

## What does an average storm look like?

In an average storm, the strength jumps to its peak in one day and then falls back in steps. Here are
all of them together, with the peak in the middle:

```chart
{"chart": "storm"}
```

**The peak stands almost alone.** The day before it and the day after it are already much weaker. Part
of that comes from how we choose it: the strongest day of three weeks is always higher than the days
beside it.

**The days before it look ordinary**, until about four days before the peak. **The week after stays a
little higher**: `#numbers.average.week_after 0` on average, against `#numbers.average.week_before 0`
in the week before. After about a week the market is back to ordinary.

This is an average, and no storm has to look like it. In one storm out of three, the week before was the
stronger one.

**Stronger peaks tend to have stronger weeks after them.** The link is `#numbers.stronger_peaks.r 1`,
where 0 is no link and 1 is a perfect one. This did not count for the answer.

## Would other choices change the answer?

We also tried five other choices. They do not count, because the answer belongs to the rules we wrote
first. "Past weeks only" compares a day with the `#numbers.limits.weeks count` weeks before it, and not with the weeks after:

| | Storms | Points |
|---|---|---|
| Price distance only | `#numbers.other_choices.range_alone.storms count` | `#numbers.other_choices.range_alone.median 1` |
| Traded only | `#numbers.other_choices.traded_alone.storms count` | `#numbers.other_choices.traded_alone.median 1` |
| Peaks from 85 | `#numbers.other_choices.from_85.storms count` | `#numbers.other_choices.from_85.median 1` |
| Peaks from 95 | `#numbers.other_choices.from_95.storms count` | `#numbers.other_choices.from_95.median 1` |
| Past weeks only | `#numbers.other_choices.past_only.storms count` | `#numbers.other_choices.past_only.median 1` |

In all five, the week after is the stronger one. In four of them the answer would still be undecided.
Among only the strongest storms, with peaks from 95, the difference is larger, and there the answer would
have been "yes".

## What this cannot tell you

- **When the next storm comes.** We find every storm by looking back.
- **Whether the price will rise or fall.**
- **Why a storm starts.** News would start one at once, but so could a crowd of people.
- **What happens within a day.** A storm that grows for a few hours starts suddenly here.
- **Long storms.** What lasts for months counts as ordinary here, because we compare each day with the
  weeks around it.
- **Anything about the last six weeks.** A day can be compared only when the six weeks after it are
  over. So the days after `#numbers.days.last date` are not here.
- **What new storms will do.** We had used these days before, for other questions. Only storms that have
  not happened yet can really test this.
