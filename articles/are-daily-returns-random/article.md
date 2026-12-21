---
title: Are Bitcoin's daily returns random?
date: 2026-12-16
status: published
summary: Three questions that get confused with one another: the shape of the distribution, whether the direction of one day predicts the next, and whether the size does.
written: Claude Opus 5
reviewed: Mihai Popescu
question: Are Bitcoin's daily returns random -- in the shape of their distribution, in their direction, and in their size?
answer: No, and not in one way. The distribution is nothing like a bell curve, the direction is barely readable and too small to act on, and the size carries memory that persists for weeks.
data: 1d757a8206342e15116049ee8c24834ed0a04729
---

Ask whether Bitcoin's price is random and you will get an argument, because
the question is three questions wearing one coat.

The first is about **shape**: are the daily moves spread the way a bell curve
says they should be? The second is about **direction**: does today's move tell
you which way tomorrow's will go? The third is about **size**: does today's
move tell you how *big* tomorrow's will be, whichever way it points?

People usually mean the second one. It is also the only one of the three where
the answer is close to yes, random — and the one that matters least, because a
price can be unpredictable in direction and still carry obvious memory in its
size. That is most of what follows.

The figures below come from `#meta.n count` days of daily closes, from
`#meta.first_day date` to `#meta.last_day date`, which give
`#numbers.n_returns count` daily returns. Returns are logarithmic throughout:
the log of today's close divided by yesterday's. The average day gained
`#numbers.mean_daily_return percent 2`, and the standard deviation of a day
was `#numbers.daily_sd percent 2` — about
`#numbers.annualised_sd percent 0` a year.

## Shape: nothing like a bell curve

Here is the distribution, with two curves laid over it. One is the normal
distribution that so much financial arithmetic assumes. The other is a
Student-t fitted to these returns by maximum likelihood, which is a bell curve
with the tails loosened.

```chart
{"chart": "distribution"}
```

The measured density is taller and narrower in the middle than the normal
curve, which is the visible half of the story. The invisible half is at the
edges, where the normal curve has already reached zero and the data has not.

The numbers say the same thing less politely. Excess kurtosis — how much
weight sits in the tails compared with a bell curve, which scores zero — comes
to `#numbers.excess_kurtosis 2`. Skewness is
`#numbers.skewness 2`, so the big days lean towards falls. Jarque–Bera, which
tests those two together, returns `#numbers.jarque_bera 0`, with a p-value too
small for a double to represent: it underflows to `#numbers.jarque_bera_p 0`.

Counting the extreme days makes it concrete. Against what a normal
distribution predicts over the same number of days:

| Beyond | Days there were | Days a bell curve predicts |
|---|---|---|
| 3 standard deviations | `#numbers.days_beyond_3sd count` | `#numbers.days_beyond_3sd_if_normal 1` |
| 4 standard deviations | `#numbers.days_beyond_4sd count` | `#numbers.days_beyond_4sd_if_normal 2` |
| 5 standard deviations | `#numbers.days_beyond_5sd count` | `#numbers.days_beyond_5sd_if_normal 3` |

That is `#numbers.days_beyond_4sd count` days past four standard deviations
where a bell curve expects `#numbers.days_beyond_4sd_if_normal 2` of one day,
and `#numbers.days_beyond_5sd count` past five where it expects
`#numbers.days_beyond_5sd_if_normal 3`.

```method
{"method": "shape"}
```

```method
{"method": "tails"}
```

## The extremes, and how long you would wait for them

The worst day in the record is `#numbers.largest_move_day date`:
`#numbers.largest_move_percent 2`%, or `#numbers.largest_move_sd 2` standard
deviations.

That number is worth sitting with. Under a normal distribution a move that far
out has a probability of `#numbers.largest_move_p_if_normal sci`, which is one
day in `#numbers.largest_move_wait_days_if_normal sci` — a wait unimaginably
longer than the age of the universe, for something that happened on a Thursday.

Under the fitted Student-t, whose
`#numbers.student_t_df 2` degrees of freedom are themselves the answer to this
section, the same day has a probability of
`#numbers.largest_move_p_if_student_t sci 1`: one day in about
`#numbers.largest_move_wait_days_if_student_t 0`. Still a rare day. Not an
impossible one.

That last figure is a statement about fit rather than a forecast: the Student-t
was fitted to a sample that contains `#numbers.largest_move_day date`, so it
has already been told that such a day happened. What it says is that one law
with loose enough tails can hold both that day and the rest of the record,
where the bell curve cannot.

The same distribution on a logarithmic axis, where the tails are visible
rather than implied:

```chart
{"chart": "distribution", "scale": "log"}
```

The ten largest moves, by absolute size:

| Day | Move | Standard deviations |
|---|---|---|
| `#charts.largest_moves.0.day date` | `#charts.largest_moves.0.percent 2`% | `#charts.largest_moves.0.sd 2` |
| `#charts.largest_moves.1.day date` | `#charts.largest_moves.1.percent 2`% | `#charts.largest_moves.1.sd 2` |
| `#charts.largest_moves.2.day date` | `#charts.largest_moves.2.percent 2`% | `#charts.largest_moves.2.sd 2` |
| `#charts.largest_moves.3.day date` | `#charts.largest_moves.3.percent 2`% | `#charts.largest_moves.3.sd 2` |
| `#charts.largest_moves.4.day date` | `#charts.largest_moves.4.percent 2`% | `#charts.largest_moves.4.sd 2` |
| `#charts.largest_moves.5.day date` | `#charts.largest_moves.5.percent 2`% | `#charts.largest_moves.5.sd 2` |
| `#charts.largest_moves.6.day date` | `#charts.largest_moves.6.percent 2`% | `#charts.largest_moves.6.sd 2` |
| `#charts.largest_moves.7.day date` | `#charts.largest_moves.7.percent 2`% | `#charts.largest_moves.7.sd 2` |
| `#charts.largest_moves.8.day date` | `#charts.largest_moves.8.percent 2`% | `#charts.largest_moves.8.sd 2` |
| `#charts.largest_moves.9.day date` | `#charts.largest_moves.9.percent 2`% | `#charts.largest_moves.9.sd 2` |

```method
{"method": "extremes"}
```

## Direction: close to unreadable

Now the question people mean. If today's return tells you something about
tomorrow's, the two are correlated, and correlating the series with itself one
day apart would show it. Doing that at every lag from one day to
`#numbers.returns_lags_tested count` gives this:

```chart
{"chart": "acf", "of": "returns"}
```

The stems are small and the dashed lines are close together. The correlation
at one day is `#numbers.returns_acf_lag1 4` — negative, so a rise is very
slightly more often followed by a fall than by another rise, and "very
slightly" is carrying the sentence.
`#numbers.returns_lags_outside_band count` of the
`#numbers.returns_lags_tested count` lags reach past the band — and a 95% band
is one that chance alone crosses about one time in twenty.

Asking about all the lags at once, rather than one at a time, gives a
Ljung–Box statistic of `#numbers.returns_ljung_box_10 2` over the first ten
lags, with a p-value of `#numbers.returns_ljung_box_10_p 3`, and
`#numbers.returns_ljung_box_30 2` over thirty, at
`#numbers.returns_ljung_box_30_p 3`. Those are below the usual threshold, so
something is there. But *something is there* and *you can use it* are different
claims. The largest correlation anywhere in the
`#numbers.returns_lags_tested count` lags is the one at lag
`#numbers.returns_acf_largest_lag count`, at
`#numbers.returns_acf_largest 4`, and a correlation that small does not pay
for a trade.

So: not quite random, and not usefully predictable either. This is the answer
that disappoints everybody.

## Size: memory in the magnitude

Now throw away the sign and ask the same question of the magnitudes alone.

```chart
{"chart": "acf", "of": "absolute_returns"}
```

All `#numbers.absolute_returns_lags_outside_band count` of the
`#numbers.absolute_returns_lags_tested count` lags are outside the band,
starting at `#numbers.absolute_returns_acf_lag1 4` for one day and staying
clearly positive a month out. Ljung–Box gives a p-value of
`#numbers.absolute_returns_ljung_box_10_p sci` over ten lags and
`#numbers.absolute_returns_ljung_box_30_p sci` over thirty.

Those are not borderline — but they are about certainty, not about size. A
p-value that small says the memory is really there, not that it is large, and
`#numbers.absolute_returns_acf_lag1 4` is a modest correlation: knowing how big
today's move was leaves most of tomorrow's size still open. What makes it the
strongest thing these tests found is that it does not fade. It is still clearly
positive a month out, where the direction signal is lost in the noise within a
day.

A big day is followed by big days and a quiet day by quiet days. That also
offers a reading of the first section — a distribution built from alternating
calm and violent stretches is not one distribution at all, and pooling them
would produce tails that no single bell curve can account for. How much of the
excess kurtosis it accounts for is a question these figures do not answer, and
would need a model of the changing variance to settle.

```method
{"method": "memory"}
```

## Volatility is not a number

The clustering is easier to see directly. Here is the standard deviation of
the returns over a rolling `#numbers.volatility_window_days count`-day window,
annualised:

```chart
{"chart": "volatility"}
```

It ran from `#numbers.lowest_volatility percent 0` on
`#numbers.lowest_volatility_day date` to
`#numbers.highest_volatility percent 0` on
`#numbers.highest_volatility_day date`, a ratio of
`#numbers.volatility_ratio 1` between the quietest month and the loudest, with
a median of `#numbers.median_volatility percent 0`.

A single figure for "Bitcoin's volatility" is therefore a summary of nothing
much. The honest form of the sentence names a period.

```method
{"method": "volatility"}
```

## The answers

The thresholds below were written down in this article's question note before
the analysis ran, so that no result could fail to be interpretable afterwards.

**Shape: no.** Normal would have meant excess kurtosis within about ±0.3 and a
Jarque–Bera p above 0.05. The kurtosis is `#numbers.excess_kurtosis 2` and the
p-value underflowed.

**Direction: detectable, and too small to act on.** Up to three lags outside
the band with both p-values above 0.05 would have been a clean no;
there are `#numbers.returns_lags_outside_band count` lags out and the p-values
are below 0.05, so the clean no is not available. What is available is the
size of the effect, and it is tiny.

**Size: yes, and the mark was set low.** More than three lags out with tiny
p-values was the mark for memory in the magnitude.
`#numbers.absolute_returns_lags_outside_band count` of
`#numbers.absolute_returns_lags_tested count` are out, at p-values near the
limit of what a double can represent. That the memory exists is past argument;
its size at any one lag is moderate, and its persistence is the striking part.

**Volatility: not a constant.** A ratio above 2 was the mark. It is
`#numbers.volatility_ratio 1`.

## How to check this

Every figure above is read out of `results.json` in this article's folder,
which was written by the `analysis.py` beside it and committed with this text.
Neither has changed since. The folds through the article show the functions
that produced each section, cut out of that file rather than retyped.

The analysis pinned the datasets at a commit, named in the byline at the top,
and the charts here are drawn from the results rather than from the data as it
stands today — so they will not drift as the datasets grow. The dashboard
shows the current data instead, and [the price over this article's
period](index.html?charts=price&from=2017-08-17&to=2026-12-13) is the window
these returns were taken from.

One thing a reader should know, and the question note says it too: this is a
replication. The same question was answered once before in the browser, with
statistics written by hand, and that work was withdrawn unpublished because
hand-written estimators are the weakest link between data and claim.

Every figure that version reported came back here from a named library call,
agreeing to the digits it had printed — including the
`#numbers.returns_lags_outside_band count` lags it flagged in the direction
test. One thing did change: that version drew a flat band across every lag,
where `statsmodels` widens the band with each lag by Bartlett's formula. The
widening is small over `#numbers.returns_lags_tested count` lags, and no
crossing moved. Those
old figures are not in this article's results, so that comparison is the one
claim here a reader cannot check against `results.json`; it is recorded in the
project's roadmap instead.

All of which is reassuring about the old arithmetic and beside the point about
the method. The reason to prefer this one is not that the old numbers were
wrong.
