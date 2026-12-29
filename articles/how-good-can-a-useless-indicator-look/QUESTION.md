# How good can a useless indicator look?

**Written:** before the analysis

Nothing described under **Method** had been computed on the real prices when
this was written, on 2026-12-29. This is what was known:

- The price became about 10 times higher in the first half of these days, and
  about 1.2 times higher in the second.
- It rose on 51% of all the days.
- The method was tried on made-up prices only. What came out is below.

## Question

If we try a thousand useless indicators, will the best one beat holding bitcoin?

An indicator is a number for each day that is supposed to say where the price
goes next. A useless one has nothing to do with the price. We know ours are
useless, because we make them from random numbers.

## Data

`datasets/daily_price.json` at commit
`e82a2370c4dc6071ec06554425435e76c8d6ae0e`, field `close`. One market, BTCUSDT
on Binance. Days are UTC days. The last 3,416 daily changes are used, the same
as in `what-counts-as-predicting-the-price`, cut into two halves of 1,708:

| Part | Days | Used for |
|---|---|---|
| The search | 2017-08-22 to 2022-04-25 | choosing the best indicator |
| The years after | 2022-04-26 to 2026-12-28 | seeing what the chosen one does next |

## Method

**No real indicator is tested.** The indicators are made up. The prices are real.

**Two kinds of useless indicator.** Both are normal random numbers around zero
(`numpy.random.Generator.standard_normal`):

| Kind | How it moves |
|---|---|
| Jumpy | A new number each day, which has nothing to do with the day before |
| Slow | Each day is 0.95 of the day before plus something new (`scipy.signal.lfilter`), so it stays on one side of zero for about ten days on average |

Many real indicators are slow, because they are averages of many days. A slow one
also trades less, and so pays less.

**What it says.** Above zero means "up" for the next day, and below zero means
"down". After "up" we hold bitcoin for that day, and after "down" we hold none
and earn nothing. Each purchase or sale costs 0.1%, which is an assumption.
There is no borrowing and no bet on a fall. The rival buys once at the start of
the part, pays the same cost once, and holds to its end.

**A search** makes 1,000 indicators of one kind and keeps the **best**: the one
that ends the search years with the most money. We repeat the search 500 times
for each kind, each time with new indicators, because one search could be lucky.

**The main figure** is how many of the 500 searches end with a best indicator
that has more money than the rival, over the search years. There are two such
figures, one for each kind.

These are reported beside the answer and do not decide it:

- **How good the best looks.** Its money against the rival's, and how often it is
  right: the middle value of the 500 searches.
- **Fewer tries.** The same after 1, 10 and 100 indicators instead of 1,000.
- **The years after.** What the best indicator does in the years that were not
  searched: its money against the rival's, and how often it beats the rival. For
  comparison, how often any of the useless indicators does so there.
- **Our own rules.** How often the best passes rule 3 of
  `what-counts-as-predicting-the-price`, being right more often than luck allows
  one person who tries once (`scipy.stats.binom.ppf`), and how often it passes
  rules 3 and 4 together. In the search years, and in the years after.
- **The bar for many tries.** The share right that the luckiest of 1, 10, 100 and
  1,000 goes above only 5% of the time: `scipy.stats.binom.ppf` at 0.95 to the
  power of one over the number of tries. This treats the tries as separate.

## What this method can see

Tried on 180 sets of made-up prices of each sort, one search for each set and
kind. "Rising" is ten times higher in the search years and 1.2 times in the
years after, as the real price was. "Flat" ends each half where it began.

| | Rising, jumpy | Rising, slow | Flat, jumpy | Flat, slow |
|---|---|---|---|---|
| Best of 1 beats the rival | 0% | 4% | 11% | 40% |
| Best of 10 | 3% | 31% | 70% | 100% |
| Best of 100 | 24% | 94% | 100% | 100% |
| **Best of 1,000** | **85%** | **100%** | **100%** | **100%** |
| Its money against the rival's | 1.3 times | 2.5 times | 4.0 times | 7.4 times |
| How often it is right | 52.5% | 52.6% | 52.4% | 52.4% |
| It also passes rule 3 | 7% | 8% | 38% | 38% |
| It beats the rival in the years after | 9% | 34% | 10% | 42% |

So "yes" is the likely answer for the slow kind, and the jumpy kind may land on
either side of the limit. **What is not known is by how much**, and how often our
own rules would be fooled: that changed from 7% to 38% with the prices.

That the best one does badly in the years after is certain and not a finding. It
is useless, so its past cannot help it.

## What would count as an answer

| | Result | Answer |
|---|---|---|
| 1 | Both kinds beat the rival in at least 95% of the searches | **Yes** |
| 2 | Both kinds do in 5% or less | **No** |
| 3 | Anything else | **It depends**, and the article gives both figures and says on what |

The third line covers every other pair, also when one kind says yes and the
other no, or when both are in between.

The 95%, the 1,000 and the 0.95 of the slow kind are choices.

## What no result here can show

- **Whether any real indicator is useful.** None is tested.
- **How many tries somebody else made.** They have to say so.
- **The exact effect of a thousand real indicators.** Real ones resemble one
  another, so a thousand of them are fewer than a thousand separate tries.
- **What happens in other years.** Holding was hard to beat in the search years,
  because the price rose ten times.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-29, as written above.

Two things were added that decide nothing: how many times higher the price ended
in each part, and on what share of its days it rose. The check on made-up prices
is part of `analysis.py`, so that a reader can run it: `python analysis.py tried`.
It uses other random numbers than the table above, so it differs from it, by 8
points at most.

Two more were added while the text was written, to see what the answer rests on:
the best of 1,000 when each purchase or sale costs 0.3%, and the same search in
the second half of the days, with the first half as the other years.

A review of the text then found that the bar of rule 3 is not the luck of our
indicators. It is that of somebody as good as always saying "up", and ours are as
good as a coin. The bar stays as it was written. Added beside it:

- the bar for a coin, and how often the winners pass it;
- the best of 1,000 at no cost and at 0.15%;
- how often the winners trade, what they end with in the years after if trading
  is free, and how far the price moved on the days they were right and wrong.
