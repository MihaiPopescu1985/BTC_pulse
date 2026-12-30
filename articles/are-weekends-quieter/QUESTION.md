# Are weekends quieter than the rest of the week?

**Written:** before the analysis

What was known on 2026-12-30:

- That weekends are quieter is common knowledge, and two articles here have
  leaned on it.
- **The price part is not a fresh question.** *Can the size of a move be
  predicted?* found, on nearly the same days, that a weekend is less often
  large than a weekday. Only how much, and the order of the days, is new.
- The transactions, the amounts and the fees had been seen as daily charts,
  where a weekly pattern can show. No average by day of the week had been
  computed for any of them.

## Question

Are Saturdays and Sundays quieter than Monday to Friday, and by how much? In
what order do the seven days come, from the busiest to the quietest?

"Quiet" can mean several things, so four are measured, each on its own:

| | What it measures | Where from |
|---|---|---|
| Transactions | How many there were | `datasets/daily_tx_size.json`, the eight bands added up |
| Bitcoin moved | How many bitcoins they carried | `datasets/daily_amounts.json` |
| Fee rate | What a place in a block cost: the median rate | `datasets/daily_fees.json`, field `median_rate` |
| Price distance | How far the price travelled: `ln(high / low)` | `datasets/daily_price.json` |

The fee rate is there because blocks have limited room. When they are full, a
busy day cannot show many more transactions, but it can show a higher fee.

## Data

At commit `5a5a5e239bd489af5b21e1d6f7f99597a92e7ee1`.

**From Monday 2017-08-21 to Sunday 2026-12-27**: 488 whole weeks, with no day
missing from any of the four. The start is the first whole week of prices. Last
day used: **2026-12-27**.

**Days are UTC**, as in all the datasets. For somebody in New York, the first
hours of a UTC Monday are still Sunday evening, and the first hours of a UTC
Saturday are still Friday evening.

## Method

**Every week is compared with itself.** For each measure, the natural logarithm
of each day is taken (`numpy.log`). From the average of Saturday and Sunday we
subtract the average of Monday to Friday (`numpy.mean`). That gives one figure
per week, 488 for each measure. Growth over nine years cannot decide the
answer, because no week is compared with another, and with logarithms one
enormous day counts for less.

**The main figure** is the average of those 488 figures, turned back into a
ratio (`numpy.exp`). A ratio of 0.8 means that a weekend day has 80% of what a
weekday has: 20% quieter.

**Its range** comes from
`statsmodels.api.OLS(weeks, ones).fit(cov_type="HAC", cov_kwds={"maxlags": 8})`
and `conf_int(alpha=0.0125)`, because one week may resemble the next. Eight
weeks is the same choice as in the article about fees and coins. The range is
98.75% and not 95% because there are four measures: 5% divided by four.

**The order of the days.** Each day is compared with the average of its own
week, in logarithms, and averaged over the weeks. The seven days are listed
from the highest to the lowest. An order always comes out, even from noise, so
all 21 pairs of days are tested with the same regression on their difference,
and the p-values of each measure are corrected together
(`statsmodels.stats.multitest.multipletests`, `method="holm"`, 5%). Two
neighbours in the list that cannot be told apart are shown as such.

**Does it hold in both halves?** The same ratio for the first 244 weeks and the
last 244.

Two things are reported beside the answer and do not decide it:

- **How often.** In how many of the 488 weeks the weekend was quieter than the
  weekdays, for each measure.
- **What the method says when there is nothing to find.** The seven days of
  every week are shuffled (`numpy.random.Generator.permuted`, seed 1), 1,000
  times, and the range is computed for each measure. It should leave out 1 in
  about 1.25% of them. If it is much more, the article says so.

**Tried on made-up days before this was written**, with no real data. With no
weekend in them, the range left out 1 in at most 2 of 100 cases. With weekends
exactly 10% quieter, it left out 1 in 81 to 100 of 100, less often when the
days were wilder and drifted more. The test of the pairs found an order that
was not there in at most 7 of 100.

## What would count as an answer

For each measure, read from the top; the first line that fits is its result,
and one always does. *R* is the ratio.

| | Result | Name |
|---|---|---|
| 1 | The range leaves out 1, and the two halves are on different sides of 1 | **Depends on the period** |
| 2 | The whole range is below 1, and *R* is 0.9 or less | **Quieter** |
| 3 | The whole range is below 1, and *R* is above 0.9 | **Quieter, but too little to matter** |
| 4 | The whole range is above 1, and *R* is 1.11 or more | **Busier** |
| 5 | The whole range is above 1, and *R* is below 1.11 | **Busier, but too little to matter** |
| 6 | The range contains 1, and all of it is between 0.9 and 1.11 | **About the same** |
| 7 | Anything else | **Undecided** |

A range that ends at exactly 1 contains it, and a half of exactly 1 is on
neither side, so it counts as a different one.

Then the answer to the question:

- **Yes**, if all four are "Quieter".
- **No**, if none is.
- **Partly**, otherwise, and the answer names which are and which are not.

0.9 is a judgement about size: one part in ten, less than most readers would
notice on a chart. 1.11 is the same step in the other direction.

The order of the days has no yes or no. It is a description, with the
neighbours that cannot be told apart named.

## What no result here can show

- **Why.** Offices, banks and exchanges that rest at the weekend would all look
  the same here.
- **How many people.** Transactions are counted, not people, and one
  transaction can pay hundreds.
- **What was really paid.** Bitcoin moved includes the change that comes back to
  the sender.
- **The hours.** A day is one figure, so a quiet night in one country and a busy
  morning in another are added together.
- **When to act.** An average over nine years does not say what next Sunday's
  fee will be.
- **Other markets.** The price is from one exchange, Binance.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-30, as written above.

Four things were added on the same day, after the result was known, because the
number of transactions had changed sides between the two halves. They decide
nothing:

- the same ratio for each calendar year, a week belonging to the year of its
  Monday;
- the range of each year;
- the range of each half, and not only its ratio;
- the order of the days in each half, after a review of the article, because the
  order of the whole period hid that it had changed for the transactions.
