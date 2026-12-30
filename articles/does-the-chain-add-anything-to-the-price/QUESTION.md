# Does the chain add anything to a prediction made from the price alone?

**Written:** before the analysis

What was known on 2026-12-30:

- *Does the price move first, or the chain?* compared the same seven measures of the
  chain with the next day of the price, **on nearly the same days as here**. For which
  way the price goes, all seven were shown to say little. For how far it travels, the
  highest were bitcoin moved at 0.09 and very large transactions at 0.06, and both were
  "not clear". So the days are not new to us. This is why **all seven measures are used
  together**, and not the ones that looked best.
- It looked at one measure at a time. What the seven say together was not known, and
  no prediction had been made with them.
- How far the price travels can be told a little from its own past: *Can the size of a
  move be predicted?*
- **What we expect:** for which way, that the chain adds nothing. For how far, a small
  gain or an unclear result.

## Question

If we already use the price's own past to predict its next day, does the prediction
get better when we also use what the chain shows?

It is asked separately for two things about the next day: **how far** the price
travels, and **which way** it goes.

## Data

The six daily datasets of the site, at commit
`6a3ed7e065be6a20989f310e51f31bf4a880fc28`. Last day used: **2026-12-29**. Days are UTC
days, and the price is of one market, BTCUSDT on Binance.

| What is predicted | Measure |
|---|---|
| How far | `ln(ln(high / low))` of the next day |
| Which way | `ln(close / close of the day before)` of the next day |

The second logarithm in "how far" keeps a few extreme days from deciding everything.

## Method

**Two predictions of the same day,** made by the same recipe
(`numpy.linalg.lstsq`, a straight-line fit). Both are made when the day before has
ended.

| | What it knows |
|---|---|
| **Price only** | The day of the week. How far the price travelled, and which way it went, each as the average of the last 1, 7 and 28 days |
| **Price and chain** | All of that, and the last day of the seven measures of the chain |

**The seven** are those of *Does the price move first, or the chain?*, copied from
there: bitcoin moved, transactions, very large ones, fee rate, splitting, largest
holders, addresses. From each the average of the 28 days before it is taken away.

**No day is predicted from itself or from a later one.** The first predictions are
learned from the days from 2017-09-22 to 2019-09-17. They are used for 28 days. Then
both are learned again from all the days so far, and so on.

**2,660 days are judged, from 2019-09-18 to 2026-12-29.** They are 95 periods of 28
days.

**The error** of a prediction is the squared distance between what it said and what
happened, averaged over the days.

**The main figure is the gain:** by how many percent the error of "price and chain" is
smaller than the error of "price only". Below zero, the chain made the prediction worse.
This can happen when there is nothing to learn: seven more numbers bring seven more
chances to learn something by accident.

**Its range.** The difference between the two errors is averaged in each of the 95
periods, and the range of the average comes from `scipy.stats.ttest_1samp(...)
.confidence_interval()`, divided by the error of "price only". Two things are tested, and
they share the 5%, so each range is one of 97.5%.

## What would count as an answer

Once for how far and once for which way. The first line that fits:

| | When | Answer |
|---|---|---|
| 1 | The whole range is above zero, the gain is 1% or more, and there is a gain in the first 47 periods and in the last 48 | **Yes, it adds something** |
| 2 | The whole range is above zero | **A little**: it is there, but it is below 1% or was not there in both halves |
| 3 | The whole range is below 1% | **No**, nothing that matters |
| 4 | Anything else | **Not clear** |

The 1% is a judgement. It is the same limit as the 0.1 of the article before, where one
day explains one part in a hundred of the next.

**A "yes" for which way would not mean that the price can be predicted.** For that it
would have to pass the rules of *What counts as predicting the price?*, on days that
nobody has seen.

**Reported beside it, deciding nothing:**

- the gain when only one of the seven is added, for each of them. The best of seven is
  partly luck, and the article says so where it shows them;
- the gain when both predictions also know how much was traded on the market the day
  before, which is not on the chain. If the gain goes away then, the chain said something
  that the market already shows;
- the gain for the average of the next seven days in place of the next day. The article
  before saw a link there. On made-up data this was mostly not clear even when the
  chain did help, so it is not judged;
- how much better "price only" is than always saying the average so far;
- the gain in each half.

## What the rules do on made-up series

Tried before this was written, with no real data: 200 made-up histories of each kind, as
long as the real one, with quiet weekends and wild stretches. The numbers are percentages.

**How far:**

| In the made-up history | Yes | A little | No | Not clear |
|---|---|---|---|---|
| The chain says nothing about the next day | 0 | 0 | 100 | 0 |
| It moves with the price on the same day only | 0 | 0 | 100 | 0 |
| It explains about 1% of what is left | 2 | 1 | 28 | 69 |
| About 2% | 34 | 0 | 2 | 64 |
| About 3% | 72 | 0 | 0 | 28 |
| About 5% | 99 | 0 | 0 | 1 |
| Something hidden moves both | 0 | 0 | 74 | 26 |
| Something hidden moves both, strongly | 78 | 0 | 0 | 22 |

For which way the counts were close to these: 0 false "yes", and 5, 46, 84 and 100
"yes" for 1, 2, 3 and 5%.

**Three things follow, and the article has to say them:**

- **The rules seldom see a small gain.** If the chain explains 1 or 2%, "not clear" is
  the most likely answer.
- **"No" is about these predictions.** When the chain explained 1%, the prediction could
  use only about a third of it, because it also had to learn it.
- **A "yes" does not mean that the chain leads.** When something hidden moves both, the
  chain can help to predict the price without coming first.

Knowing also the last seven days of each measure was tried on the made-up histories.
It made the predictions worse, so only the last day is used.

## What no result here can show

- **That the chain can never help.** This is one simple recipe with seven measures. Another
  recipe, or another measure, may do better.
- **What happens within a day.** We have one value for each day.
- **What causes what.**
- **Whether anybody can earn from it.**
- **What other markets, news or futures would add.** They are not in our data.

## Changes to the method after looking

The method is unchanged. The analysis was run on 2026-12-30, as written above.

**One figure stands beside the promised ones** and decides nothing: the gain when "price
only" also knows how much was traded, without the chain. It was written into the analysis
before it was run, but it is not in the list above. It is needed to read the promised figure
that knows the trade.

For the next seven days, the last six days have no seven days after them. They are left out
of the last period.

`python analysis.py tried` repeats the trial on made-up histories with 100 of each kind and
other random numbers. It gave nearly the same counts as the table above.
