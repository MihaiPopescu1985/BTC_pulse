# Does the price move first, or the chain?

**Written:** before the analysis

What was known on 2026-12-30:

- **No comparison of one day with another day had been made** between the price
  and the chain. On the same day they had been compared, in *Do indicators repeat
  each other?*, each value against its own past year. The most alike were the fee
  rate and the change of the price over 200 days, at 0.36. How wild the days are and
  the share of very large transactions were at 0.23.
- Both are quieter on weekends: *Are weekends quieter than the rest of the week?*
- How far the price travels in a day says something about the next days: *Can the
  size of a move be predicted?*
- **What we expect:** that the chain follows the size of the price's moves, and that
  nothing here says which way the price will go.

## Question

When something unusual happens on the chain, has the price already moved, or does
it move afterwards?

"The chain" is what Bitcoin's own records show: how much was sent, what it cost,
and who holds it. **"First" is about time, and not about cause.** The question is
only whether one day of the one says something about the next day of the other.

It is asked separately for two things about the price: **how far** it travels, and
**which way** it goes.

## Data

The six daily datasets of the site, at commit
`6a3ed7e065be6a20989f310e51f31bf4a880fc28`. Last day used: **2026-12-29**.

**3,387 days are judged, from 2017-09-21 to 2026-12-29.** The prices start on
2017-08-17, and the first judged day needs 35 days before it.

| | Measure of a day |
|---|---|
| **Price** | |
| How far | `ln(high / low)` |
| Which way | `ln(close / close of the day before)` |
| **Chain** | |
| Bitcoin moved | `ln` of `daily_amounts.json` |
| Transactions | `ln` of the eight bands added up |
| Very large ones | `ln` of the share of transactions of 1000 BTC or more |
| Fee rate | `ln` of `median_rate` |
| Splitting | `ln(created / spent)` |
| Largest holders | Change of the share of all bitcoin held by addresses with 1000 BTC or more |
| Addresses | `ln(addresses / addresses of the day before)`, all bands together |

Two on the price and seven on the chain make **14 pairs**. Each is looked at in both
directions, which makes **28 tests**.

## Method

**Against usual.** From each value the average of the 28 days before it is taken
away. So a day is compared with its own month, and not with other years. Only
"which way" is used as it is.

**Is there something the past does not already say?** Wild days follow wild days, and
busy days follow busy days, with no help from the other side. So for each test the
next day is first estimated from what was known without the other series: the day of
the week, and the last seven days of the same series
(`statsmodels.api.OLS`). The same is taken out of the other series. What
is left of the two is compared. All values are turned into ranks first
(`scipy.stats.rankdata`), so that a few extreme days do not decide.

**The main figure, *r***, is the correlation between what is left of today in one and
what is left of tomorrow in the other. At 0, today says nothing about tomorrow that
the past did not say.

**Its range.** `statsmodels.api.OLS(...).fit(cov_type="HAC",
cov_kwds={"maxlags": 28})` on the two, made standard (`scipy.stats.zscore`), and then
`conf_int()`. The 5% is shared by the 28 tests, so each range is one of 99.82%
(0.05 / 28).

**Each of the 28 gets one of three results:**

| Result | When |
|---|---|
| **Says something** | The range leaves out zero, *r* is 0.1 or more in either direction, and it has the same sign in the first 1,693 days and in the last 1,694 |
| **Says little** | The whole range is between -0.1 and 0.1 |
| **Open** | Anything else |

0.1 is a judgement. At 0.1, today explains one part in a hundred of what is left of
tomorrow.

## What would count as an answer

**For each pair:**

| Price about the chain | Chain about the price | The pair |
|---|---|---|
| Says something | Says little | **Price first** |
| Says little | Says something | **Chain first** |
| Says something | Says something | **Both ways** |
| Says little | Says little | **Neither** |
| Any other | | **Open** |

A pair is never called "price first" only because the other direction was not found.
The other direction has to be shown to be small.

**The answer,** once for how far and once for which way, each with seven pairs. The
first line that fits:

| | Result | Answer |
|---|---|---|
| 1 | At least one pair is "both ways", or there is one "price first" and also one "chain first" | **It goes both ways** |
| 2 | At least one pair is "price first" | **The price moves first** |
| 3 | At least one pair is "chain first" | **The chain moves first** |
| 4 | All seven are "neither" | **Neither says much about the other's next day** |
| 5 | Anything else | **Open** |

The article names the pairs. "The price moves first" from one pair of seven is about
that one.

**Reported beside it, deciding nothing:**

- the same figure for the same day in place of the next;
- the same figure for the average of the next seven days, in case an effect is slow;
- for each test on how far that comes out as "says something": *r* again, when the
  average of the series' own last 28 days is also known. See the trap below.

## What the rules do on made-up series

Tried before this was written, with no real data: 200 made-up histories of each
kind, about as long as the real one, with quiet weekends and wild stretches.

| In the made-up history | Price about the chain | Chain about the price |
|---|---|---|
| Nothing to do with each other | Says something in 0 of 100 | 0 of 100 |
| The chain follows a day later, weakly (0.1) | 29 of 100 | 0 |
| The chain follows a day later (0.15) | 98 | 0 |
| The chain reacts on the same day (0.3) | 96 | 0 |
| **Something hidden moves both** (0.3) | 0 | 1 |
| **Something hidden moves both, strongly** (0.6) | 0 | **76** |

**The last line is a trap.** When something slow that we do not see, such as a period of
excitement, moves both, the chain can show it more clearly than one day of the price
does. Then the chain seems to come first, although it does not lead. So "chain
first" for how far can mean this too, and the article has to say so.

When the two had nothing to do with each other, "says little" came out in 97 to 99 of
100, so the rules can also answer "neither".

## What no result here can show

- **What causes what.** News can move the price in a minute and the chain hours later.
- **What happens within a day.** We have one value for each day. If the chain follows
  within hours, both are on the same day, and only the part that lasts until the next
  day is seen.
- **Small delays.** A payment is on the chain only when it is in a block, which takes
  minutes or hours, and the time that a block carries can be wrong by up to two hours.
  This can make the chain look a little late.
- **What happens inside exchanges**, where most trading is and where nothing is
  written on the chain.
- **Whether anybody can earn from it.** That has its own rules, in *What counts as
  predicting the price?*

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-30, as written above.

`python analysis.py tried` repeats the trial on made-up histories with 100 of each
kind and other random numbers. It gave nearly the same counts as the table above.

The rules left something out. A relation that is surely there and is smaller than 0.1
has no name of its own: it is "open" unless its whole range is below 0.1. Six of the
28 came out like that. They stay "open".
