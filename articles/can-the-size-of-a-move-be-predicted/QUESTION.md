# Can the size of a move be predicted, if not its direction?

**Written:** before the analysis

Nothing described under **Method** had been computed on the real prices when
this was written, on 2026-12-30. The method was chosen on made-up prices only.
This is what was known:

- `are-daily-returns-random` found that large days tend to follow large days, on
  nearly the same days as here. The link from one day to the next was real and
  modest, and it lasted for weeks. **So "no" would be a surprise.** What is not
  known is how often a simple rule is right.
- `has-bitcoin-become-calmer` measured how the size of an ordinary day changed
  over the years.
- That weekends are quieter is common knowledge.

## Question

Can a simple rule tell whether the price will move more than usual tomorrow?

The size of a move is how far the price went, up or down. The rule does not say
which way.

## Data

`datasets/daily_price.json` at commit
`7de86c9f45cab9f3f228eff2127752413365fc8e`, field `close`. One market, BTCUSDT
on Binance. Days are UTC days. The first close is of 2017-08-17 and the last day
used is **2026-12-29**, which gives 3,421 daily changes.

The first 364 changes are only the past of the first call. The rule is judged on
the 3,057 days from 2018-08-17 to 2026-12-29.

## Method

**The size of a day** is `ln(close / close of the day before)` without its sign
(`numpy.log`, `numpy.diff`, `numpy.abs`).

**The usual size** is the median of the last 364 days (`numpy.median`): half of
them moved more and half less. 364 days are 52 whole weeks. It moves along with
the days, so a calm year is compared with itself and not with a wild one.

**The rule.** When a day ends, take the median size of the last 14 days. If it is
above the usual size, say "large" for tomorrow. Otherwise say "small". Tomorrow
is large if its size is above the same usual size. Nothing from tomorrow is used
to make the call.

**The main figure** is the share of the 3,057 days on which the rule is right.

**The luck bar** is rule 3 of `what-counts-as-predicting-the-price`: the share
right that somebody as good as always naming the more common answer goes above
only 5% of the time (`scipy.stats.binom.ppf`). One rule is tried, once, so it is
the bar for one try.

**Rule 4 of that article is not used.** It asks for more money than holding, and
a size without a direction does not say when to buy.

These are reported beside the answer and do not decide it:

- **Three simple rivals.** Always the more common answer; the same as today, so a
  large day is followed by a large one; and the calendar, which says "large" for
  Monday to Friday and "small" for the weekend.
- **How much larger.** The median size on the days called "large", against that on
  the days called "small", each day divided by its usual size.
- **Wild days.** A wild day is more than 3 times the usual size. On what share of
  the wild days had the rule said "large", and on what share of all days does it
  say so?
- **The direction.** The same idea for up and down: if the price rose over the
  last 14 days, say "up". It has its own luck bar. This is a second try, and
  is there for comparison.
- **Other lengths.** 1, 7, 28 and 56 days instead of 14.
- **The years.** The main figure in each half of the days and in each calendar
  year.

**If a rival is right as often as the rule, or more often, the answer says so in
the same sentence.** The rule would then add nothing to it.

## What this method can see

Tried on 400 sets of made-up prices of each sort, as many days as the real ones.
"Memory" is how strongly wild and calm stretches come and go; one half fades in
30 days.

| Made-up prices | Right | Above the luck bar | Right 60% or more | Large against small |
|---|---|---|---|---|
| No memory | 50.1% | 3% of the sets | 0% | 1.0 times |
| No memory, slowly calmer | 50.3% | 0% | 0% | 1.0 times |
| Weak memory | 55.4% | 100% | 0% | 1.3 times |
| Medium memory | 60.5% | 100% | 60% | 1.8 times |
| Strong memory | 64.8% | 100% | 100% | 2.4 times |

The luck bar is near 52%. With no memory the rule passes it less than 5% of the
time, and even weak memory is found. One result moves by about 2 or 3 points
either way through luck.

Prices that only become calmer do not fool the rule. Prices with quiet weekends
do not either, since 14 days always hold two of them. The calendar is right 60%
of the time on such prices.

**14 days** was chosen here: it was the best length, or within a point and a half
of the best, whether a stretch fades by half in 7, 14, 30 or 90 days.

## What would count as an answer

| | The rule is right on | Answer |
|---|---|---|
| 1 | 60% of the days or more | **Yes** |
| 2 | More than the luck bar, but less than 60% | **A little** |
| 3 | The luck bar or less | **No** |

There is one figure and the three lines cover every value of it.

The 60% is a choice. On the made-up prices it is where the days called "large"
move nearly twice as much as those called "small". The 14 days, the 364 days and
the 3 times of a wild day are choices too.

## What no result here can show

- **Which way the price will go.** A large day can be a fall or a rise.
- **How to earn money from it.** That is another question.
- **That size cannot be predicted better.** This is one simple rule. A "no" or "a
  little" is about this rule, and a better one may exist.
- **Why wild days come together.**

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-30, as written above.

**One sentence above is wrong.** It says that the rule adds nothing if a rival is
right as often. The calendar was right slightly more often, so this was checked,
and it does not follow: two rules can be right equally often on different days.
As promised, the answer names the calendar in the same sentence.

The check was added after seeing that result, and it decides nothing:

- how often a day was large after each call of the rule, apart for weekdays and
  weekends;
- the days on which the rule and the calendar said different things, and which of
  the two was right (`scipy.stats.binomtest`);
- how often both were right when they said the same.

Counted for the text, from figures that were already there: in how many calendar
years the rule was above that year's luck bar, and above always naming that year's
more common answer.

The wild days are told the other way round: how many days after each call were wild,
and not how many wild days had been called "large". It is easier to read and says the
same. The promised figures are in `results.json`.

A review of the text then found that the rule and the calendar are equal only over
all the days. Added: the calendar in each half of the days, and who was right in each
half when the two said different things.

The check on made-up prices is part of `analysis.py`, so that a reader can run it:
`python analysis.py tried`. It uses other random numbers than the table above, so
it differs from it by a point or so, and by 3 points for the 60%.
