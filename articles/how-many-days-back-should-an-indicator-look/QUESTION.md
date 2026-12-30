# How many days back should an indicator look?

**Written:** before the analysis

What was known on 2026-12-30:

- Wild days tend to come together, so for that property some length will say
  something about the days after.
- **One of the five has been looked at before.** *Can the size of a move be
  predicted?* tried 1, 7, 14, 28 and 56 days for the size of the moves, against
  the next day and not the next 28. All of them did about as well.
- Weekends are quieter: *Are weekends quieter than the rest of the week?*
- For the other four, no length had been compared with another.

## Question

Many indicators look at the last 20 or 50 days. Those numbers are a habit. Does
another length say more about the days that follow?

**Never about whether the price goes up or down.** A length chosen for that
would only be the one that was lucky. Each indicator measures a property of the
days, and is asked about the same property in the next 28 days: do wild days say
that wild days follow?

Five indicators of phase 13 in `ROADMAP.md` have a length that can be measured
this way. A *change* is `ln(close / close the day before)`.

| | Property | Over a number of days | Now |
|---|---|---|---|
| Wildness | How much the days change | Standard deviation of the changes | 20 |
| Trading | How much is traded | Average volume | 20 |
| Straightness | Straight there, or back and forth | Distance gained, divided by distance travelled, in logarithms | 20 |
| Falls | Whether the falls are wilder than the rises | Squared falls, as a share of all squared changes | 20 |
| Turning | Whether the direction keeps changing | Share of the days that went the other way than the day before | 50 |

A day with no change keeps the direction of the day before it. Falls are
written as a share and not as falls divided by rises, because a week without a
rise would divide by zero. The order of the days is the same.

## Data

`datasets/daily_price.json` at commit
`66458b7803e237c222672766af34e73a374e19ba`, from 2017-08-17. Last day used:
**2026-12-29**.

A length is judged on **2,846 days, from 2019-02-16 to 2026-12-01**. The first
has 182 days behind it and a year of those to be compared with. The last still
has 28 days after it. All lengths are judged on the same days.

## Method

**The lengths: 7, 14, 21, 28, 49, 91 and 182 days.** All are whole weeks. Twenty
days hold sometimes five weekend days and sometimes six, and weekends are
quieter, so such an indicator moves when nothing has happened. That is why
**20 becomes 21, and 50 becomes 49**, whatever the result. These two are called
the *present* lengths below.

**Each value is compared with its own past**, as every indicator will be shown:
on what share of the 365 days before was it lower? Equal values count half
(`scipy.stats.percentileofscore`, `kind="mean"`). The same is done for the next
28 days: their value is ranked among the 365 spans of 28 days that ended by the
day we stand on. So nothing is compared with a later day, and lengths whose
values have different sizes can be compared.

**The main figure is the agreement**: the correlation between the two ranks over
the 2,846 days (`numpy.corrcoef`). 1 is perfect and 0 means that the indicator
says nothing about the next 28 days.

**Luck.** Neighbouring days share most of their past and future, so they are not
2,846 separate pieces of evidence. The days are cut into 31 blocks of 91 days,
the 25 days left over being the earliest. Each day's part in the agreement, or
in the difference between two agreements, is averaged in each block, and
`scipy.stats.ttest_1samp` asks whether the 31 averages differ from zero. A day's
part is `r + a*b - r*(a*a + b*b)/2`, where `a` and `b` are the two ranks made
standard (`scipy.stats.zscore`) and `r` is the agreement. This is the usual
approximation, and it averages to `r`.

Two sets of tests for each property, each corrected together
(`statsmodels.stats.multitest.multipletests`, `method="holm"`, 5%):

1. Is the agreement of any length above zero? Seven tests, one-sided.
2. Does the agreement of any other length differ from that of the present one?
   Six tests, two-sided.

## What would count as an answer

For each property, read from the top; the first line that fits is its result.

| | Result | What is done |
|---|---|---|
| 1 | No length has an agreement above zero, by the first tests | **Cannot be measured.** The present length stays, and the page says that it is a habit |
| 2 | At least one other length passes all three conditions below | **Change** to the one of those with the highest agreement |
| 3 | Anything else | **Keep** the present length |

The three conditions of line 2:

- its agreement is higher than the present one's, by the second tests;
- it is higher by at least 0.05;
- it is higher in the first 1,423 days and also in the last 1,423, each with its
  own agreement.

If two lengths have exactly the same agreement, the shorter one is taken.

0.05 is a judgement. A smaller gain would not be worth a new number on a page.

The question of the article has one answer for each property. **Yes**, another
length says more, if any of the five is "Change"; **no, as far as we can see**,
if none is.

**Reported beside it, deciding nothing:** the best length in each half, and the
same agreements when the next 14 or the next 56 days are asked about instead of
28.

## What the rules do on made-up prices

Tried before this was written, with no real price: 150 made-up histories of each
kind.

- **When nothing could be said**, line 1 was the result in 89 to 95 of 100, and a
  change in at most 1.
- **When wild days came together**, line 1 was never the result for wildness. The
  lengths from 7 to 28 days came out nearly the same, and 21 was never changed.
- **When the present length was much too long**, at 182 days, the rules changed
  it in 33 to 42 of 100. At 91 days, in 13 to 21.

So the rules rarely make a wrong change, and **often miss a right one**. "Keep"
means that nothing was shown to be better. It does not mean that the present
length is the best.

## Looked at again

Once a year, in January, with the data to the end of December: the same rules in
a new article, first in January 2028. A length that changes is changed for the
whole history of the indicator, and the date of the change is written down.

The rule that gives a chance for each day on the dashboard is not touched by any
of this. It never changes, whatever is found here.

## What no result here can show

- **Which way the price will go**, or how to earn anything.
- **That the best length stays the best.** Nine years hold few separate periods.
- **The best length for another purpose.** Somebody who asks about tomorrow, or
  about next year, may need another one.
- **The lengths between the seven**, which were not tried.
- **Other markets.** The price and the volume are from one exchange, Binance.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-30, as written above.

Two checks were added on the same day, after the result was known, and they
decide nothing.

Every agreement for straightness was below zero, and the first tests
only ask about above. So the same seven tests are also made in both directions,
corrected together in the same way.

After a review of the article, the tests of the agreements are also made with the
blocks cut in each of the 91 possible places, because where the first block starts
is arbitrary.
