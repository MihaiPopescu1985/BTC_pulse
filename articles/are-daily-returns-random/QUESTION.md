# Are Bitcoin's daily returns random?

**Written:** before the analysis

Written before this analysis ran, and with one thing a reader should know: the
same question was answered once already, in JavaScript, with statistics written
by hand. That work was withdrawn unpublished on 2026-12-15 because hand-written
estimators are the weakest link between data and claim, but its figures are
known and are compared with these at the end. So this is a replication, not a
first look, and the method below was fixed before anything was rerun rather
than before anything was ever computed.

## Question

Bitcoin's price moves every day. Does the size of today's move tell you
anything about tomorrow's -- and are the moves spread the way a normal
distribution says they should be?

Three separate questions, which get confused with one another:

1. **Shape.** Are daily returns normally distributed?
2. **Direction.** Does the sign and size of one day's return predict the next
   day's?
3. **Size.** Does the *magnitude* of one day's return predict the magnitude of
   the next day's, regardless of direction?

"Random" is usually meant as 2 alone. A series can be unpredictable in
direction and still be wholly predictable in size, which is most of what
follows.

## Data

`datasets/daily_price.json`, at commit
`1d757a8206342e15116049ee8c24834ed0a04729`, which is the newest commit that
touched `datasets/`. The fields used are the published ones, `timestamp` and
`close`; the day is a UTC calendar day.

Last day used: **2026-12-13**, the last complete UTC day in that commit. The
first day in the dataset is 2017-08-17, when Binance's candles start.

Returns are logarithmic: `ln(close_t / close_t-1)`. Log returns add over time,
which is what makes a 30-day volatility a sum rather than a compounding, and
they are symmetric about zero in a way percentage moves are not -- a 50% fall
and a 100% rise are the same distance apart.

Every day trades, including weekends, so there are no gaps to bridge and the
number of returns is one fewer than the number of days.

## Method

Each figure is a library call, named here so the code can be checked against
the note rather than read for its intent.

**Shape.**

- Skewness: `scipy.stats.skew`, the plain sample moment (`bias=True`).
- Excess kurtosis: `scipy.stats.kurtosis`, Fisher's definition, so a normal
  distribution scores 0 rather than 3.
- Jarque–Bera: `scipy.stats.jarque_bera`, which tests skewness and kurtosis
  together.
- Days beyond 3, 4 and 5 standard deviations from the mean, counted, against
  the number a normal distribution predicts in the same number of days:
  `2 * scipy.stats.norm.sf(k) * n`.

**Extremes.**

- The ten largest moves by absolute size, each in standard deviations.
- The probability of the largest under a normal distribution
  (`scipy.stats.norm.sf`), expressed as the number of days one would have to
  wait for it.
- The same under a Student-t fitted to the returns by maximum likelihood
  (`scipy.stats.t.fit`, then `scipy.stats.t.sf`). The fitted degrees of freedom
  are themselves an answer: a low value is a fat tail.

**Direction.**

- Autocorrelation of the log returns at lags 1 to 30, with a 95% band:
  `statsmodels.tsa.stattools.acf` with `alpha=0.05`. The band is statsmodels'
  own, from Bartlett's formula, so it widens with each lag instead of being a
  flat line.
- Ljung–Box at lags 10 and 30: `statsmodels.stats.diagnostic.acorr_ljungbox`,
  which asks whether the first 10 or 30 autocorrelations are jointly bigger
  than noise, rather than asking about each one separately.

**Size.**

- The same two tests on the absolute log returns.

**Volatility.**

- The standard deviation of the log returns over a rolling 30-day window
  (`pandas.Series.rolling(30).std()`, `ddof=1`), annualised by multiplying by
  the square root of 365. Every day trades, so the year is 365 days and not
  252.
- Reported as its lowest, highest and median, with the day each extreme falls
  on.

## What would count as an answer

Fixed before running, so that no result can fail to be interpretable.

**Shape.** Normal would mean excess kurtosis within about ±0.3, skewness within
±0.2, a Jarque–Bera p above 0.05, and the counts beyond 3, 4 and 5 sd within a
factor of two of what a normal predicts. Anything much past that is a no, and
the size of the excess kurtosis says how far past.

**Direction.** A 95% band is expected to be crossed by about 1.5 of 30 lags by
chance. Up to 3 crossings, with both Ljung–Box p-values above 0.05, is "no
detectable direction". Many crossings with tiny p-values would be a yes, and
would make the sign of the first lag worth reading.

**Size.** The same test on absolute returns, read the same way: more than 3 of
30 lags outside the band, with tiny Ljung–Box p-values, is memory in the
magnitude.

**Volatility.** A ratio of highest to lowest 30-day volatility above 2 means
volatility is not a constant and a single number for "Bitcoin's volatility" is
a summary of nothing.

**What would leave it undecided.** A Jarque–Bera p between 0.01 and 0.05, two
or three lags outside the band, or a volatility ratio near 2. None of these
would be reported as an answer in either direction.

## Changes to the method after looking

The method is unchanged. One thing the grid above did not cover, recorded here
on 2026-12-16 rather than resolved by rewriting the grid:

**Direction fell between the stated outcomes.** "No detectable direction" was
set at up to three crossings with both Ljung-Box p-values above 0.05, and a
"yes" at many crossings with tiny p-values. The result is four crossings at
p = 0.007 and p = 0.017 -- past the no, short of the yes, and past the two or
three crossings named as undecided. The article reports it as detectable and
too small to act on, which is a reading the grid does not contain. It also
reads the sign of the first lag, which the grid made conditional on the "yes"
branch that did not fire.
