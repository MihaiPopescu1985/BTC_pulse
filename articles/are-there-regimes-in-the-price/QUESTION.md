# Are there regimes in the price?

**Written:** reconstructed afterwards

Written from code that already existed, in December 2026, and it describes what
that code does rather than what it was meant to do. Nothing here was decided in
advance of looking, because the looking happened first -- which is most of why
the answer below is not one.

The code is in `archive/`. It does not run: see **Where it stands**.

## Question

Do Bitcoin's days fall into a small number of recurring states -- quiet, drifting,
violent, surging -- and can each day be labelled with the one it is in?

## Data

The price dataset, but never directly. The model consumes a table of derived
price features, of which it uses six: `r1`, `TS_50`, `ER_20`, `atr_pct`,
`band_pos` and `relative_volume_20`. A further eleven are read to describe each
fitted state afterwards.

That feature table was computed by `src.features.price_features`, which no
longer exists: the feature computation moved into the browser, where it is
JavaScript. The driver also imports `datagen` to read the prices. So the inputs
are two steps away from anything published, and both steps are gone.

No dataset commit is pinned anywhere. The driver takes a path and reads
whatever is at it, which is why nothing here can be dated.

Imports: `numpy`, `pandas`, `joblib`. No scipy, no scikit-learn, no
statsmodels.

## Method

What the code does, function by function.

A four-state Gaussian hidden Markov model with diagonal covariances, fitted by
expectation-maximisation: 80 iterations, tolerance 1e-4, covariance floor 1e-4,
seed 42, and a prior that favours staying put (self-transition 0.85). It is
initialised by k-means++ followed by twelve rounds of plain k-means. The
forward-backward recursion runs in log space, with its own `logsumexp` and its
own diagonal-Gaussian log density.

**All of it is written by hand.** The expectation-maximisation, the
forward-backward pass, the log-sum-exp, the Gaussian likelihood, the k-means++
seeding and the parameter count behind the information criterion. There is no
library call doing statistical work anywhere in the file.

Inference runs in one of two modes. `filter` uses, for each day, only the
observations up to that day. `smooth` uses the whole series.

The four labels are not learned. After fitting, each state gets a signature --
its mean return, trend strength, efficiency ratio, volatility, band width and
position, occupancy and self-transition rate, each standardised across the four
states -- and those are combined into four scores by a hand-written weighting:

    CORE  = -1.10*volatility - 0.90*|direction| - 0.50*stretch + 0.40*occupancy + 0.35*stickiness
    DRIFT =  0.95*direction  + 0.80*trend_quality - 0.55*volatility + 0.40*stickiness - 0.20*stretch
    SHOCK = -1.00*direction  + 1.05*volatility - 0.30*trend_quality + 0.20*stretch - 0.10*band_pos
    SURGE =  1.10*direction  + 0.65*trend_quality + 0.80*volatility + 0.20*band_pos + 0.10*stretch

All 24 ways of assigning the four names to the four states are tried, and the
assignment with the highest total score wins. Roughly twenty constants in there
were chosen by hand and are recorded nowhere else.

## What would count as an answer

Not recorded, and the code implies no criterion. Reconstructing what one would
have to be:

A regime label means something if it is assigned without using days that came
after it, and if what follows a label differs from what follows the others by
more than the spread within each. Neither is tested here. There is no
walk-forward harness, no held-out period and no comparison against a baseline
such as "yesterday's label" or "volatility above its median".

## Changes to the method after looking

Not recorded. The constants above, the feature subset and the sticky prior all
look chosen rather than derived, but nothing says when or against what.

## Where it stands

**The labels are not wrong so much as unearned.** `fit_hmm_pack` trains on the
entire price history. Inference in `filter` mode is honest day by day -- each
posterior uses only observations up to that day -- but the parameters it filters
with are not: the state means, the covariances, the transition matrix and the
mapping from state to label were all estimated with the whole series in hand,
the future included. Nothing ever refits on a walk-forward schedule.

Measured over 3,295 labelled days, the output looks good: 212 regime episodes,
mean length 15.5 days, the label changing on 6.4% of days, median confidence
0.999. That steadiness is partly the artefact. A model shown the whole series
has little reason to be unsure about it, and there is no way to tell the
earned part from the rest with what is here.

One trap worth knowing before anything is retrained: the mapping from state
index to label is not stable across fits, so one model's labels cannot be
compared with another's by index.

**The first job for whoever picks this up** is not a better model. It is, in
order:

1. A Python feature computation inside this article, replacing
   `src.features.price_features` and `datagen`, reading
   `datasets/daily_price.json` at a pinned commit. Until that exists nothing
   here runs at all.
2. A walk-forward harness: refit on an expanding window, label only the days
   after each fit, and compare that with the numbers above. Until that exists
   there is nothing to compare a change against, and every change will look
   like an improvement.
3. Then, and only then, the question of whether `statsmodels` can replace the
   hand-written model -- which would also settle whether 641 lines of estimator
   were ever needed.
