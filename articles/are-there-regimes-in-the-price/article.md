---
title: Are there regimes in the price?
date: 2026-12-16
status: draft
summary: A four-state hidden Markov model labelled every day quiet, drifting, violent or surging. The labels look convincing, and that is the problem with them.
written: Claude Opus 5
---

A four-state Gaussian hidden Markov model was fitted to six derived price
features and used to label each day `CORE`, `DRIFT`, `SHOCK` or `SURGE`. Over
3,295 labelled days it produced 212 episodes, averaging 15.5 days, with the
label changing on 6.4% of days and a median confidence of 0.999 — a tidy result
that cannot be believed, because the model was fitted on the whole price
history including the days it was later asked about. Day-by-day inference is
honest; the parameters it infers with are not. The four names are not learned
either: they are attached afterwards by a hand-written score over the fitted
states, with about twenty constants that appear nowhere else. So the finding is
about the method rather than the market, and it is worth keeping: a model shown
the future has little reason to be unsure, and nothing here can separate what it
earned from what it was shown.

The code is in `archive/` and does not run. It needs the feature computation
that was deleted when features moved into the browser, and the driver imports
`datagen`, which an article may not. `QUESTION.md` says what it does, what it
would take to revive it, and in what order.
