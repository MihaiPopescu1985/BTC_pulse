# How likely is a sharp fall in the next ten days?

**Written:** reconstructed afterwards

Written from code that already existed, in December 2026, and it describes what
that code does rather than what it was meant to do. Nothing here was decided in
advance of looking.

The code is in `archive/`. It does not run: see **Where it stands**.

## Question

Given what the price has done up to today, what is the probability that it
falls by a meaningful amount at some point in the next ten days -- and the
mirror question, that it rises by one?

"Meaningful" is not fixed in advance. It is set by the data: the size that the
worst of the next ten days reached on 30% of past days.

## Data

A table of derived price features, of which eleven are used: `TS_50`, `ER_20`,
`atr_pct`, `ewma_vol`, `band_pos`, `band_w`, `dist_from_mean_vol_units`,
`run_length_up`, `run_length_down`, `return_accel` and `relative_volume_20`.
The labels additionally need `close`, and `low` and `high` where present.

That feature table was computed by `src.features.price_features`, which no
longer exists: the feature computation moved into the browser, where it is
JavaScript. The driver also imports `datagen` to read the prices. So the inputs
are two steps away from anything published, and both steps are gone.

No dataset commit is pinned anywhere. The driver takes a path and reads
whatever is at it.

Imports: `numpy`, `pandas`, `joblib`, `scikit-learn`.

## Method

What the code does.

**The event.** For each day, the lowest `low` over the following ten days is
compared with today's close, giving a forward drawdown; the highest `high`
gives a forward rebound. A day is labelled a correction if its forward drawdown
is at least `X_corr`, and a rebound if its forward rise is at least
`Y_rebound`. Both thresholds are the 0.70 quantile of those forward excursions
**over the training segment only**, so the size that counts as sharp is learned
from the past and not from the period the model is tested on.

The last ten rows have no label, because the ten days they need have not
happened.

**The split is in time order**, not at random: the final 20% of labelled days
are the test set, 20% of what remains is a calibration segment, and the rest --
at least 800 days -- is training. Nothing later is ever used to fit anything
earlier.

**The model** is a scikit-learn pipeline: `StandardScaler`, then
`LogisticRegression` with lbfgs, `C=1.0`, up to 2000 iterations and
`class_weight="balanced"`. Balancing deliberately distorts the probabilities it
produces, which is what the next step is for.

**The calibration** is Platt scaling: a second logistic regression fitted to
the base model's decision function, on the forward-held calibration segment,
and probabilities are clipped to 1e-6 at either end. Two models, fitted on two
disjoint stretches of time, in order.

**The scores**, all on the test segment and all from scikit-learn: ROC AUC,
average precision, Brier score and log loss, plus a ten-bin reliability table
built with `pandas.qcut` -- predicted probability against the rate events
actually occurred in each bin.

**No statistic here is written by hand.** The model, the calibrator and every
metric are scikit-learn; the thresholds are `numpy.quantile`; the forward
extremes are a reversed `pandas.rolling`; the reliability bins are
`pandas.qcut` and a group mean. That is worth saying because of what sits
beside it in the repository, where the estimator was written from scratch.

**What it writes:** `P_CORRECTION_10D_CAL` and `P_REBOUND_10D_CAL` per day, and
a saved model pack. Rows with missing inputs stay `NaN` rather than being
filled.

## What would count as an answer

Not recorded, and the code implies no criterion, though it computes the right
quantities to form one. Reconstructing what it would have to be:

A probability is useful if it is **calibrated** -- the days it calls 30% see the
event about 30% of the time, which the reliability table and the Brier score
measure -- and if it **discriminates**, which the ROC AUC and average precision
measure, by enough to beat the two baselines that cost nothing: the event's
base rate, and a rule of thumb such as "volatility is above its median". Those
baselines are not computed, so no reported number has anything to be compared
with.

## Changes to the method after looking

Not recorded. The 0.70 quantiles, the ten-day horizon and `C=1.0` look chosen
rather than derived, but nothing says when or against what.

## Where it stands

**This one is built carefully and was never scored.** The split respects time,
the thresholds come only from training data, the calibrator sits on its own
segment, and the metrics chosen are the ones that matter for a probability. And
then nothing: no result was recorded anywhere in the repository, no metrics
were committed, and the model pack and feature table it wrote are not kept. So
there is no finding here at all -- only a method that deserves one.

Two things to be careful about when it is picked up:

- **One split is not a walk-forward test.** The test segment is the most recent
  fifth of the days, about 660 of them, which is one stretch of market
  conditions. A single AUC from it is a measurement of that stretch.
- **Balancing and calibration interact.** `class_weight="balanced"` makes the
  base model's output deliberately wrong as a probability, and Platt scaling is
  what is meant to undo that. Whether it did is answered only by the Brier
  score and the reliability table, so those cannot be skipped in favour of the
  AUC.

**The first job for whoever picks this up** is the same as for anything else
that was in `trials/`: a Python feature computation inside this article,
reading `datasets/daily_price.json` at a pinned commit, replacing
`src.features.price_features` and `datagen`. Until that exists nothing here
runs. After it, the cheapest useful commit is not a better model but the two
baselines, so that the scores mean something when they appear.
