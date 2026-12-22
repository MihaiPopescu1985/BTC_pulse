---
title: How much should be held on a given day?
date: 2026-12-16
status: draft
summary: A rule that turns regime labels and fall probabilities into a daily exposure between nought and one. It outputs a number that looks like advice and has nothing behind it.
written: Claude Opus 5
---

A policy, not a model: no statistic is estimated anywhere in it. It holds a
baseline of 0.15, scales up towards 1.0 with the conviction of the regime label
and down with the probability of a fall, moves at most a tenth per day, and
reaches zero only through an override that requires four conditions at once. An
aggressive mode adds a direction and leverage up to 2.0, with deliberately
asymmetric thresholds — easier to go long than short — and hysteresis so it does
not flip on a marginal day. It de-risks five times faster than it re-risks. All
of that is sensibly shaped, and the day-by-day loop uses only yesterday's state,
so it cannot cheat with hindsight.

What it has behind it is nothing. There is no backtest, no comparison with
holding the baseline or holding everything, no return series and no drawdown —
the words do not appear in the code. Both of its inputs are unvalidated: the
regime probabilities come from a model fitted on the whole history including the
future, and the fall probabilities from a model nobody ever scored. And it has
seventeen hand-set constants, which is enough to draw any shape over one
history. So the number it produces looks like an answer and is not one, and
that is the finding worth keeping — the most confident-looking output in the
project rests on the least. The code is in `archive/`; `QUESTION.md` says what
would have to be true before any of it means anything, and in what order.
