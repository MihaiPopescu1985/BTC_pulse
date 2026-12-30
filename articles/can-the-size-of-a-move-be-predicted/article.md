---
title: Can the size of a move be predicted, if not its direction?
date: 2026-12-30
status: published
summary: Wild days tend to come together. We tested how often a simple rule can tell whether the price will move more than usual tomorrow, with the rules for the answer written down first.
question: Can a simple rule tell whether the price will move more than usual tomorrow?
answer: A little. A rule that looks at the last two weeks was right more often than luck allows, but over all the days, simply saying "large" on weekdays and "small" on weekends did as well. Neither says whether the price will rise or fall.
data: 7de86c9f45cab9f3f228eff2127752413365fc8e
written: Claude Opus 5.6
reviewed: Mihai Popescu
---

Will Bitcoin rise or fall tomorrow? That is very hard to say. **But can we at least say
whether it will move a lot?** Wild days tend to come together, so the last two weeks may
tell us something about the next day.

They do, a little. A simple rule was right on `#numbers.rule.right percent 1` of the days,
where a coin would be right on half. But over all the days the calendar did as well: saying "large" on
every weekday and "small" on every weekend was right on
`#numbers.rivals.calendar.right percent 1`.

## The rule

The **size** of a move is how far the price went from one day's close to the next, up or
down. A move is **large** if it is above the usual size, and **small** if not. The usual
size is the middle one of the last `#numbers.rules.year count` days: half of them moved
more, and half moved less.

When a day ends, the rule looks at the last `#numbers.rules.recent count` days. If their
middle size is above the usual one, it says "large" for tomorrow. If not, it says "small".
It never uses anything from tomorrow.

We checked it on `#numbers.rule.days count` days, from `#numbers.first_day date` to
`#meta.last_day date`. The answer is "yes" if the rule is right on at least
`#numbers.rules.enough percent 0` of them, "a little" if it is right less often but more than
luck allows, and "no" for anything else.

**What luck allows** is `#numbers.rule.bar percent 1`. Large days were not exactly half of
all days, so always giving the more common answer is right on
`#numbers.rule.commoner percent 1`. If 20 people guessed with no more skill than that, about
one of them would be right on more than `#numbers.rule.bar percent 1`, by luck.

The
[rules](https://github.com/MihaiPopescu1985/BTC_pulse/blob/main/articles/can-the-size-of-a-move-be-predicted/QUESTION.md)
were [written down](https://en.wikipedia.org/wiki/Preregistration_(science)) and
[saved](https://github.com/MihaiPopescu1985/BTC_pulse/commit/3132f20164532138b3ad8ecae88c2c2ba44cac95)
before we ran this. We already knew from
[an earlier article](../are-daily-returns-random/) that large days tend to follow large days,
so a "no" would have been a surprise. We did not know how often the rule would be right.

```method
{"method": "middle_of_last"}
```

```method
{"method": "says_large"}
```

```method
{"method": "score"}
```

## The answer: a little

The rule was right on `#numbers.rule.right percent 1` of the days. That is more than luck
allows and less than the `#numbers.rules.enough percent 0` we asked for. Here it is beside
simpler ways to guess:

| Who says "large" or "small" | Right |
|---|---|
| Our rule | `#numbers.rule.right percent 1` |
| The calendar: weekdays large, weekends small | `#numbers.rivals.calendar.right percent 1` |
| Tomorrow will be like today | `#numbers.rivals.same_as_today.right percent 1` |
| Always the more common answer | `#numbers.rule.commoner percent 1` |

**Over all the days, the calendar is as good as the rule.** The two said different things on
`#numbers.beside_calendar.apart.days count` days, and the rule was right on
`#numbers.beside_calendar.apart.rule_right count` of those, which is about half.

**But they took turns.** In the first half of the days the rule was ahead:
`#numbers.halves.first.right percent 1` against `#numbers.halves.first.calendar percent 1`
for the calendar. In the second half, from `#numbers.halves.second.first_day date`, the
calendar was: `#numbers.halves.second.calendar percent 1` against
`#numbers.halves.second.right percent 1`. We looked at the halves of the calendar only after
the first results. They do not tell us which one will do better from now on.

## Do they know the same thing?

No, as far as we can see. We looked at this only after we saw how well the calendar did, so
it is something to test on new days, and not a part of the answer.

If the rule only repeated the calendar, its call would tell us nothing more once we know
whether tomorrow is a weekday. The figure shows how often a day was large after each call.

```chart
{"chart": "calls"}
```

**The call matters on both kinds of days.** On weekdays,
`#numbers.beside_calendar.large.weekdays.after_large percent 0` of the days were large after
the rule said "large", and `#numbers.beside_calendar.large.weekdays.after_small percent 0`
after it said "small". On weekends it was
`#numbers.beside_calendar.large.weekends.after_large percent 0` and
`#numbers.beside_calendar.large.weekends.after_small percent 0`. So "small" on a weekday is
no better than tossing a coin, and "small" on a weekend is the clearest call.

**The kind of day matters too.** A weekend was less often large than a weekday, whatever the
rule said. When the rule and the calendar agreed, they were right on
`#numbers.beside_calendar.agree.right percent 0` of the days. But they agreed on only
`#numbers.beside_calendar.agree.days count` of the `#numbers.rule.days count` days. On
the others they contradicted each other, so together they gave no call at all.

```method
{"method": "beside_the_calendar"}
```

## How much larger is "large"?

A typical day after "large" moved `#numbers.larger.ratio 1` times as much as a typical day
after "small", each measured against its own usual size.

**It says a little about wild days too.** We call a day wild if it moves more than
`#numbers.rules.wild count` times the usual size. There were `#numbers.wild.days count` of
them. After "large", `#numbers.wild.after_large percent 0` of the days were wild, and after
"small" `#numbers.wild.after_small percent 0`. So a wild day is more likely after "large".
But most days after "large" are not wild, and "small" is no promise of a quiet day.

## And the direction?

We tried the same idea on up and down: if the price rose over the last
`#numbers.rules.recent count` days, say "up", and if not, say "down". It was right on
`#numbers.direction.right percent 1` of the days. Luck allows
`#numbers.direction.bar percent 1`, so this shows no skill. **The last two weeks say a little
about how far the price will go, and this rule found nothing in them about which way.**

## How sure is this?

**It was right more often in the first half.** In the first half of the days the rule was right on
`#numbers.halves.first.right percent 1`, and in the second half on
`#numbers.halves.second.right percent 1`. Luck allows `#numbers.halves.second.bar percent 1`
there, so what is left is small and less certain. Part of the fall can be luck too.

**A single year shows little.** The rule was above what luck allows in
`#numbers.years_counted.above_bar count` of the `#numbers.years_counted.all count` calendar
years, two of which are not complete. One year has few days, so luck can go further in it.
Still, in `#numbers.years_counted.all count` years the rule did better than always giving
that year's more common answer only `#numbers.years_counted.above_commoner count` times.
That is a hard rival, since nobody can know a year's more common answer before it is over.

**The number of days we look back does not change the answer.** We chose
`#numbers.rules.recent count` days on made-up prices, before we saw the real result:

| Days the rule looks back | Right |
|---|---|
| 1 | `#numbers.lengths.days_1.right percent 1` |
| 7 | `#numbers.lengths.days_7.right percent 1` |
| 14 | `#numbers.rule.right percent 1` |
| 28 | `#numbers.lengths.days_28.right percent 1` |
| 56 | `#numbers.lengths.days_56.right percent 1` |

All of them are above what luck allows, and none reaches
`#numbers.rules.enough percent 0`.

**We chose the limit.** The `#numbers.rules.enough percent 0` is our idea of a useful rule.
Somebody who asks for less would call this a "yes".

## What this cannot tell you

- **Which way the price will go.** A large move can be a rise or a fall.
- **How to earn money from it.** Knowing that a day may be large does not tell you whether to
  buy or sell.
- **That nobody can do better.** We tested one simple rule. One that uses both the last weeks
  and the calendar may be right more often, and we have not tested one.
- **Why wild days come together, or why weekends are quieter.** We only counted.
