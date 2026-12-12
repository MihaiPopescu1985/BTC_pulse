# trials

Work kept because it is worth returning to, not because it runs. Nothing here
is on the publishing path, nothing here is tested, and **the imports are
broken** -- these files were written to sit inside a package that no longer
exists. Fixing that is the first job of whoever picks one up, and it is not
worth doing in advance.

See `GUIDELINES.md` for where finished work goes instead.

## The regime model

`regime_hmm.py` is a Gaussian hidden Markov model written from scratch: log-space
forward-backward, k-means++ initialisation, diagonal covariances, no sklearn. It
labels each day with one of four regimes. `run_regime_hmm.py` drives it,
`hazard_calibrated.py` and `run_hazard_train.py` add calibrated hazard
estimates, and `exposure.py` with `run_exposure.py` turn both into a single
exposure series.

**What is wrong with it, and it is not the model.** `fit_hmm_pack` trains on the
entire price history. Inference then runs in `filter` mode, which is honest --
each day's posterior uses only observations up to that day -- but the parameters
it filters with are not: the state means, the covariances, the transition matrix
and the mapping from state to label were all estimated with the whole series in
hand, including the future. Nothing here ever refits on a walk-forward schedule.

Measured over 3295 labelled days, the output looks good: 212 regime episodes,
mean length 15.5 days, the label changing on 6.4% of days, and a median
confidence of 0.999. That apparent steadiness is partly the artefact. A model
that was shown the whole series has little reason to be unsure about it.

So the labels are not wrong so much as unearned, and there is no way to tell
which from what is here.

**If this is picked up again, the first thing to build is the walk-forward
harness, not a better model.** Refit on an expanding window, label only the days
after each fit, and compare that against these numbers. Until then there is
nothing to compare a change to, and any improvement will look like an
improvement.

One more trap worth knowing: the mapping from state index to label is not stable
across retrains, so a saved model's labels cannot be compared to another's by
index.
