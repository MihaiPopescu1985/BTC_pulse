---
title: How likely is a sharp fall in the next ten days?
date: 2026-12-16
status: draft
summary: A calibrated probability of a meaningful drop within ten days, built with the right precautions and never once scored.
written: Claude Opus 5
---

Each day was given two probabilities: that the price would fall by a meaningful
amount at some point in the next ten days, and that it would rise by one, with
"meaningful" set by the data rather than by hand — the size the worst of the
next ten days reached on 30% of earlier days. The construction takes the usual
traps seriously: the days are split in time order rather than at random, the
thresholds are estimated from the training stretch alone, and a second model
calibrates the first on its own forward-held segment, so a stated 30% is meant
to be 30%. Nothing is written by hand; the model, the calibration and every
score come from scikit-learn.

And then it was never scored. No metric was recorded anywhere, no reliability
table survived, and the model it trained was not kept — so this draft has no
finding, only a method that still deserves one. What it needs first is the
feature computation that was deleted when features moved into the browser; what
it needs next is the two baselines nobody computed, the event's base rate and a
volatility rule of thumb, because without them an AUC is a number with nothing
to beat. The code is in `archive/` and does not run; `QUESTION.md` says what it
does and in what order to revive it.
