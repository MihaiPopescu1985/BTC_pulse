# Is splitting and merging coins related to the fees?

**Written:** before the analysis

Nobody had compared the two series when this was written, but neither was
unseen. What was known, on 2026-12-27:

- Both are charts on the dashboard, and the last month of each had been looked
  at, one above the other. Fees were low: the median rate on 26 December 2026
  was lower than on 86% of the 365 days before it. In the 30 days to that day,
  1.7 million more coins were spent than created. **That is where the question
  came from, so that month is not evidence for the answer.**
- The coins chart had been seen over its whole history, with its peaks of
  splitting in 2015 and in 2023 and 2024, and its strongest merging day,
  2023-10-15.
- The fees had not been looked at beside the coins for any period but that
  month, and no correlation between them had been computed.

## Question

When it is cheaper to use Bitcoin, do people merge more of their coins?

A payment uses up whole coins and creates new ones. **Splitting** is creating
more than were used up, **merging** is creating fewer. Each coin used makes a
transaction bigger, and the fee is paid by size, so merging is cheapest when
the fee rate is low. If people act on that, cheap weeks lean towards merging
and expensive weeks towards splitting.

The question is whether the two move together. It is not whether one causes the
other, which these data cannot settle.

## Data

At commit `dafff30ca1da870dc2bc5322175e3bda7ccc3937`:

- `datasets/daily_fees.json`, field `median_rate`: the fee rate, in satoshi per
  virtual byte, that half of the day's transactions paid no more than.
- `datasets/daily_coins.json`, fields `created` and `spent`.
- `datasets/daily_tx_size.json`, the eight bands added up: the number of
  transactions, used only in the check on busy weeks.

**From Monday 2017-01-02 to Sunday 2026-12-20**: 520 whole weeks, with no day
missing from the fees or the coins. Last day used: **2026-12-20**.

The start is a choice. In the early years blocks had room to spare and a fee
was mostly whatever the wallet's default was, so it said little about what using
Bitcoin cost. It also leaves out the splitting peaks of 2015, which had already
been seen.

## Method

**One row per week, Monday to Sunday, UTC.** Fees and activity both follow the
days of the week, and two series that share a weekend look related when they
are not. A whole week removes that.

- **Fee:** the natural logarithm of the median of the week's seven daily rates
  (`numpy.median`, `numpy.log`).
- **Splitting:** `ln(created / spent)`, each added up over the week first. Above
  zero is splitting, below zero is merging. A ratio, so that a busy week does
  not count for more only because it is busy.

**Changes, not levels.** Each week is compared with the week before it
(`numpy.diff`), which gives 519 changes. Two series that drift over ten years
look related whether they are or not.

**The main figure** is the Spearman rank correlation of the two series of
changes, `scipy.stats.spearmanr`. Ranks, because both series have extreme weeks
and a few of them should not decide the answer.

**Its 95% interval** is the one for the slope between the standardised ranks
(`scipy.stats.rankdata`, `scipy.stats.zscore`), which is the same number as the
correlation: `statsmodels.api.OLS(...).fit(cov_type="HAC",
cov_kwds={"maxlags": 8})`, then `conf_int()`. The ordinary interval assumes that
one week says nothing about the next, and changes of this kind do not behave
that way. Eight weeks is fixed here and is not tuned.

**Does it hold in both halves?** The same correlation for the changes in the
first 260 weeks and in the last 260, separately.

Three things are reported beside the answer and do not decide it:

- **How it looks in plain counts.** Each week's fee is ranked among the 52 weeks
  before it, `scipy.stats.percentileofscore` with `kind="mean"`. Among the weeks
  in the lowest fifth and those in the highest fifth, how many leaned towards
  merging. A description, with no test attached.
- **Busy weeks.** Busy weeks are expensive, and may split or merge for reasons
  of their own. The same regression with the ranked change in the number of
  transactions beside the fee, to see whether the fee's part remains.
- **What the method says about unrelated data.** The fees are moved against the
  coins by every possible number of weeks from 26 to 493 (`numpy.roll`), so that
  no week meets its own fee, and the correlation is computed each time. If the
  real one does not stand out from these, the article says so.

## What would count as an answer

Read from the top; the first line that fits is the answer, and one always does.
*r* is the main figure.

| | Result | Answer |
|---|---|---|
| 1 | The interval contains zero, and *r* is between -0.2 and 0.2 | **No relation found** |
| 2 | The interval contains zero, and *r* is outside that | **Undecided**: too uncertain to say |
| 3 | The interval leaves out zero, and *r* is between -0.2 and 0.2 | **Related, but too weakly to matter** |
| 4 | *r* is 0.2 or more in either direction, and the two halves have opposite signs | **Undecided**: it depends on the period |
| 5 | *r* is 0.2 or more, and both halves are positive | **Yes**: cheaper weeks go with more merging |
| 6 | *r* is -0.2 or less, and both halves are negative | **Yes, but the other way round**: cheaper weeks go with more splitting |

*r* of exactly 0.2 in either direction counts as outside, and a half of exactly
zero counts as an opposite sign.

0.2 is a judgement about size. Below it, knowing how the fee ranked would
explain less than one part in twenty-five of how the splitting ranked, which is
too little to call the fees a reason for anything.

## What no result here can show

- **That fees cause merging.** Something else may move both.
- **What people do.** Coins are counted, not people: one company can merge
  thousands of coins in an hour.
- **A slow response.** Somebody who waits months for a cheap week is seen only
  in the week they act.

## Changes to the method after looking

None. The analysis was run on 2026-12-27, as written above.
