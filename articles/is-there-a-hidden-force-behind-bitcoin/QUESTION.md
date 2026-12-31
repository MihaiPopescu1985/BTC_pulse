# Is there a hidden force behind Bitcoin's price and chain?

**Written:** before the analysis

What was known on 2026-12-31:

- **The price and the chain are linked on the same day.**
  `does-the-price-move-first-or-the-chain` says so, and it used days that are
  used here too, the closed ones among them. So "nothing at all" would be a
  surprise, and the open question is how many forces there are, and who feels
  each.
- The number of forces has not been measured, not even roughly. The method was
  tried on made-up days only.

## Question

Objects fall, and nothing is seen to pull them. So there is a force, and it can
be described before anybody knows what it is.

Bitcoin's price and its chain change every day. **Do they change together, as if
something unseen pushed them? Is it one thing or several, and does the same one
push both the price and the chain?**

"Force" is a picture. What is measured is a **shared cause**: something that
makes several measures move on the same days. The question is about how strongly
things move, and not about whether the price goes up or down.

## Data

The daily datasets of the site, at commit
`711116fafa3245283f158f8d7e9fd956a96042e5`: `daily_price.json`,
`daily_amounts.json`, `daily_tx_size.json`, `daily_fees.json` and
`daily_coins.json`. Last day used: **2026-12-30**.

Six measures of each day, two of the market and four of the chain:

| | Measure | How |
|---|---|---|
| Market | How far the price travelled | `ln(high / low)` |
| Market | How much was traded | `ln(volume)` |
| Chain | How much bitcoin moved | `ln(amount)` |
| Chain | How many transactions there were | `ln` of the eight bands added up |
| Chain | What a transaction paid | `ln(median_rate)` |
| Chain | Whether coins were merged or split | `ln(spent / created)` |

**Left out because they are tied by arithmetic**, which would look like a force:
the day's fees added up (the rate, times the transactions), the coins created and
the coins spent taken separately (more transactions make more of both), and the
addresses (they change because coins move).

**The days are cut in two before anything is measured:**

| | Days | Used for |
|---|---|---|
| Older days | 1,872, from 2017-11-16 to 2022-12-31 | Finding the forces |
| Closed days | 1,460, from 2023-01-01 to 2026-12-30 | Checking whether the same ones are there |

## Method

**1. Take away what is already known.** From each value is subtracted the median
of the same weekday in the 13 weeks before (`pandas`, `rolling(13).median()`).
That removes the weekly rhythm and the slow growth, and uses only the past. What
is left says whether a day was unusual for its time. In each part of the days the
values are then replaced by their ranks, on a bell curve
(`scipy.stats.rankdata`, `scipy.stats.norm.ppf`), so that a few wild days do not
decide everything.

**2. Count the forces.** The more the measures move together, the larger the first
eigenvalues of their correlations (`numpy.corrcoef`, `numpy.linalg.eigvalsh`). To
know what luck gives, each measure is moved in time by a different random number
of days, at least 60, and the end is joined to the beginning. That breaks
every link between them, and keeps the memory each one has. It is done 2,000
times. Eigenvalues are counted from the largest, for as long as each is above what
95% of the moved sets give in its place, and at most three: six measures cannot
hold more. Plain shuffling is not used, because it would also destroy the memory,
and two slow measures look alike by luck more often than two quick ones.

**3. See who feels each one**, with factor analysis
(`sklearn.decomposition.FactorAnalysis`, `rotation="varimax"` when there are two
or more). It gives each measure a number for each force, from -1 to 1. A measure
**feels** a force at 0.4 or more, without the sign. That is about a sixth of its
movement.

**4. Check on the closed days.** Steps 2 and 3 are repeated there from nothing. A
force is **confirmed** when the closed days hold one with nearly the same six
numbers: a likeness of 0.9 or more, without the sign
(`sklearn.metrics.pairwise.cosine_similarity`), each being the other's best match.
A confirmed force is **shared** when at least one measure of the market and at
least one of the chain feel it, in both parts.

The limits (0.4, 0.9, 95%, 13 weeks) are judgements, set before looking.

## What would count as an answer

Read from the top; the first line that fits is the answer.

| | Result | Answer |
|---|---|---|
| 1 | No force in the older days | **No.** They move together no more than luck gives |
| 2 | Forces in the older days, none confirmed | **Undecided.** Something was there and did not stay the same |
| 3 | At least one confirmed force is shared | **Yes**, the price and the chain feel the same one |
| 4 | At least one confirmed, none shared, and one is felt by two or more measures | **Separate forces.** What pushes several measures does not reach both the price and the chain |
| 5 | Anything else | **Only a weak tie** |

**How many** is answered only if both parts give the same number and all are
confirmed. Otherwise the article says "at least" the number confirmed.

**Reported beside it, deciding nothing:**

- how long each confirmed force lasts: how alike its strength is from one day to
  the next, and up to 60 days later (`statsmodels.tsa.stattools.acf`);
- the ten days on which it was strongest, without looking for what happened on
  them. That is for a later article;
- the same count with 8 and with 26 weeks instead of 13;
- whether the direction of the day, `ln(close / open)`, goes with any of them
  (`scipy.stats.spearmanr`).

## What the rules do on made-up days

Tried before this was written, with no real data: 60 made-up sets of each kind,
with 200 moved sets for each count. Each measure had its own memory, its own
growth and its own weekly rhythm.

| What was put in | What the rules said |
|---|---|
| No force | 0 confirmed in all 60. In about 3 of 100 a force was found in the older days |
| One, felt by all six at 0.6 or more | One, shared, in all 60 |
| One, felt by all six at 0.35 | One confirmed in 97 of 100, and hardly ever called shared |
| Two, one of the market and one of the chain | Two confirmed in 97 of 100, never called shared |
| Two, one felt by both sides and one by the chain alone | Two, one of them shared, in all 60 |
| One, of the chain alone | One, never called shared |
| One that stopped before the closed days | Found in the older days, never confirmed |

## What no result here can show

- **What the force is.** News, habits, other markets and many people deciding at
  once would all look the same here.
- **That there is a force at all, rather than one measure pushing the others.** If
  a wild price makes people send bitcoin, the two move together too. A shared
  cause and a chain of causes cannot be told apart from days alone.
- **A force that only one of the six measures feels.** It looks like that
  measure's own noise.
- **A slow one.** Whatever changes over many months is taken away in step 1.
- **Anything about tomorrow.** All six are measured on the same day.
- **A tie by arithmetic that is left.** The number of blocks found in a day is
  partly luck, and more blocks hold more transactions and more bitcoin. So a force
  felt by the chain alone, and gone the next day, may be only that. The article
  must say so if it finds one.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-31, as written above.

**After a review of the article, on the same day,** two figures were added. They
decide nothing, and the results above stay as they were.

- How long the network's force lasts, although it is not confirmed. The rules said
  that a force felt by the chain alone, and gone the next day, may be only the luck
  of the blocks. It is not gone the next day.
- How alike the market's force is in the two parts on the four measures of the
  chain alone. It is less alike there than on all six.
