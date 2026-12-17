---
name: statistics-for-articles
description: Statistical traps in BTC_pulse's articles about daily prices and returns - significance mistaken for effect size, multiple testing across lags, in-sample probabilities, log versus simple returns, correlating trending series, and look-ahead. Use when writing or reviewing an article's analysis.py, choosing a test, or reading a result into prose.
---

# Statistics for articles

Scoped to what this repository's datasets support: daily closes, daily amounts,
and transactions in value bands. Returns, distributions, autocorrelation,
volatility. When an article goes somewhere else, this file grows from that
article rather than guessing ahead of it.

**Every statistic comes from a pinned library** -- numpy, scipy, statsmodels,
scikit-learn -- named in `QUESTION.md` by the call that computes it, and never
hand-written. That is `AGENTS.md`'s rule, and it is also the first defence
against everything below: a library's documentation tells you what its test
assumes, and your own arithmetic does not.

## Significance is not effect size

The trap that caught the pilot. A p-value answers "is this really there?" A
correlation, a ratio, a count answers "how big is it?" A tiny p-value on a lot
of data says the effect is *detected*, not that it *matters*.

With 3,400 days, a correlation of 0.05 is significant and useless. Say both
numbers, and say which question each answers. The pilot's Size section is the
model: p-values "not borderline", then "they are about certainty, not about
size", then the correlation itself, called modest.

In prose, "strongly autocorrelated" is an effect-size claim. "Clearly
autocorrelated" is a significance claim. Do not reach for the first when you
measured the second.

## Multiple testing

Thirty lags against a 95% band expects about 1.5 crossings by chance. Finding
two proves nothing. The band is per-lag, not per-family.

So, in this order: say how many tests you ran, say how many crossings chance
predicts, use a portmanteau test -- `statsmodels.stats.diagnostic.acorr_ljungbox`
-- for the joint question, and never report the largest of thirty
correlations without saying it was the largest of thirty. That qualification
belongs in the summary too, not only in the section: a summary that drops it
makes a stronger claim than the section it summarises.

## Probabilities quoted in-sample

A distribution fitted to the data and then used to say how surprising that data
is has answered nothing. "A Student-t with these parameters puts the worst day
at 1 in 900" is circular when the parameters came from a sample containing that
day.

Either say it is in-sample and descriptive, or hold out. For an article, saying
so is usually the honest and sufficient fix -- it is a description of the fit,
not a prediction, and should not be written as one.

A normal distribution is a different case: nobody fitted it, so "a bell curve
would expect this once in N years" is a fair comparison. Compute N from the
library (`scipy.stats.norm.sf`), cite it as a result, and do not derive it in
prose -- a figure worked out in a sentence is still a typed figure.

## Log versus simple returns

This repository uses log returns, `ln(close_t / close_t-1)`, throughout, and an
article says so where it first uses them. They add over time, which is what
makes a sum of daily returns mean anything.

They are not interchangeable with simple returns. The difference is small for
small moves and large exactly where these articles look -- the tails. A -50%
day is -0.69 in logs. So: never mix the two in one series, and when quoting a
single day's move to a reader, say which one the number is.

## Trending series correlate with each other

Price trends. So does cumulative transaction count, and so does almost
everything in `datasets/` measured as a level. Correlating two of them measures
that both went up over nine years, and will give you 0.9 for any pair.

Correlate *changes*, not levels. If a question really is about levels, it needs
cointegration rather than correlation, and that is a different article with a
different pre-registration.

## Look-ahead

Anything a reader could act on must have been computable on the day. A rolling
window that includes the day it describes, a threshold tuned on the whole
series, a "which weeks resembled this one" search that is allowed to return
later weeks -- each turns a description into a prediction that could not have
been made.

The incomplete current day is the smallest version of this and the viewer drops
it already: a part-day is not a small day.

## Two checks before handing over an analysis

- **What would this test say about random data?** Generate some, run it, look.
  A test that fires on noise is measuring your pipeline.
- **Does every figure in the results get used, and does every figure in the
  text exist in the results?** The second is tested. The first is not, and an
  unused result is usually a question the article stopped asking halfway.
