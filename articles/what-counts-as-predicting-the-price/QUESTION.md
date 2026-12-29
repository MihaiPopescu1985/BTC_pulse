# What counts as predicting the price?

**Written:** before the analysis

Nothing described under **Method** had been computed on the real prices when
this was written, on 2026-12-29. The price itself was not unseen, and this is
what was known:

- The price rose on 51% of the 3,420 days, on 54% of 488 weeks and on 47% of
  114 stretches of 30 days.
- The average move was 2.3% in a day, 6.5% in a week and 17% in 30 days, and the
  largest 10% of the days hold 36% of all the movement.
- Being right on the smallest 70% of the days and wrong on the rest loses about
  twice what it gains.
- By simple arithmetic, with a cost of 0.2% for going in and out, about 54% of
  days right is enough to pay that cost. **That is a lower bar than the one
  used here**, which is to earn more than somebody who only held bitcoin.
- The price is about eleven times higher at the end than at the start.
- The method was tried on made-up prices only.

## Question

Is being right 70% of the time enough to say that somebody can predict
Bitcoin's price?

"Predict" here means the direction: will the price be higher or lower after a
day, a week or 28 days. How large the move will be is another question, with
another measure, and is left to another article.

## Data

`datasets/daily_price.json` at commit
`e82a2370c4dc6071ec06554425435e76c8d6ae0e`, field `close`. One market, BTCUSDT
on Binance. Days are UTC days. The last 3,416 daily changes are used, from
**2017-08-22** to **2026-12-28**, because that number divides into whole weeks
and whole stretches of 28 days. So all three are measured over the same time.

| Ahead | Periods, none overlapping |
|---|---|
| 1 day | 3,416 |
| 7 days | 488 |
| 28 days | 122 |

## Method

**No real prediction is tested.** The predictors are made up, and we decide how
often each one is right. The prices are real.

**What a predictor does.** Before each period it says "up" or "down". After "up"
it holds bitcoin for that period, and after "down" it holds none and earns
nothing. It never borrows and never bets on a fall. Each time it buys or sells
it pays 0.1%, which is an assumption.

**Its rival** buys once at the start and holds to the end.

**Three kinds of predictor.** Being right equally often on every period is only
one way to reach 70%:

| Kind | On the smallest move | On the largest move |
|---|---|---|
| Better on small moves | 20 points above its average | 20 points below |
| Even | its average | its average |
| Better on large moves | 20 points below | 20 points above |

In between, the chance changes evenly with the rank of the move by size. The 20
points are a choice.

**The needed share** is the main figure. It is the smallest whole percentage,
from 50 to 100, at which at least 95% of 10,000 predictors end with more than
the rival (`numpy.random.Generator.random`, `numpy.log`). So it includes the
bad luck a predictor of that skill can have. There are nine: three distances
ahead and three kinds.

Four things are reported beside the answer and do not decide it:

- **Luck.** The share right that only 5% of predictors without any skill reach,
  for each distance: `scipy.stats.binom.ppf`, with the chance of the better of
  "always up" and "always down".
- **The cost.** The nine again, with no cost and with 0.3%.
- **The years.** The nine again, for the first and the second half alone.
- **The starting day.** Weeks and 28-day stretches cut from each other possible
  day: the lowest and the highest needed share.

## What this method can see

Tried on 60 sets of made-up prices of each sort, with 400 predictors each. The
middle value of the needed share:

| Made-up prices | Ahead | Better on small moves | Even | Better on large moves |
|---|---|---|---|---|
| No rise overall | 1 day | 65 | 55 | 50 |
| | 7 days | 65 | 56 | 50 |
| | 28 days | 69 | 60 | 51 |
| Ten times higher at the end | 1 day | 66 | 56 | 50 |
| | 7 days | 69 | 60 | 51 |
| | 28 days | 76 | 67 | 58 |

With no rise, 70% was enough everywhere in 58 of 60 sets, and with a rise in none
of 60. So the answer can go either way, and **the real price rose about as much
as the second sort**, which makes "it depends" the likely answer. Fewer periods
and a stronger rival both raise the bar.

**The three kinds were certain to differ**, because we made them differ. That
they do is not a finding. How far apart they are on the real moves is.

## What would count as an answer

| | Result | Answer |
|---|---|---|
| 1 | All nine needed shares are 70 or less | **Yes, 70% is enough** |
| 2 | All nine are above 70 | **No, 70% is not enough** |
| 3 | Some are and some are not | **It depends**, and the article says on what |

On the made-up prices the second line never came up, and it would be a surprise.

The 95% and the 20 points are judgements. All nine shares are published.

## The rule this article proposes

Written before the results, for the articles that will try to predict a
direction. A prediction counts when all of these hold:

1. What is predicted, and how far ahead, was written down before looking.
2. It is judged only on days that were not used to make it.
3. It is right more often than luck allows: above the share under **Luck**, for
   the number of periods it was judged on.
4. It ends with more than the rival after costs, over those same periods.
5. The number of things that were tried is stated.

No percentage is on the list. If the answer above is "yes, 70% is enough", the
article has to say that a percentage would have done.

## What no result here can show

- **Whether anybody can predict the price.** The predictors are made up.
- **What a real predictor would earn.** Real ones are right in runs, and these are
  right or wrong independently each time.
- **What is needed when betting on a fall or borrowing.** Both are left out.
- **The needed share in other years.** It rests on how much the price rose in
  these.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-29, as written above.

Three things were added that decide nothing: the share of each kind of predictor
that beats the rival when it is right 70% of the time, the average move over
each distance, and how many times higher the price ended, in all and in each
half. The check on made-up prices is part of `analysis.py`, so that a reader can
run it: `python analysis.py tried`. It makes fewer tries than the table above.

After a review of the text, on the same day, more was added. It decides nothing
either, and the nine needed shares did not move:

- the needed shares when only half of the predictors have to beat the rival;
- the needed shares of those better on small moves, with 10 and with 30 points
  instead of 20;
- how often the ones that did not beat the rival turned out right, for 28 days
  ahead and better on small moves;
- in how many of the nine cases 70% is enough at each other cost and in each half.
