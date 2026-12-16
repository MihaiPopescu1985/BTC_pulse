# How much should be held on a given day?

**Written:** reconstructed afterwards

Written from code that already existed, in December 2026, and it describes what
that code does rather than what it was meant to do. Nothing here was decided in
advance of looking.

The code is in `archive/`. It does not run: see **Where it stands**.

## Question

Given a label for what kind of day it is and a probability that a sharp fall is
coming, how much of a position should be held today -- and how fast may that
answer change from yesterday's?

## Data

Not the datasets. This reads the **outputs of two other pieces of work**: the
four regime probabilities with their label and confidence, and the two
calibrated hazard probabilities. It also reads two raw features directly,
`TS_50` and `band_pos`, for the risk-off conditions.

Both upstream pieces are drafts of their own, and neither produces anything at
present: one needs a Python feature computation that no longer exists, the
other needs the same and has never been scored. So this one is two unmet
dependencies deep, which matters more here than anywhere else -- see **Where it
stands**.

No dataset commit is pinned anywhere.

Imports: `numpy`, `pandas`. Nothing else.

## Method

**There is no statistic here at all.** Nothing is estimated, fitted or
inferred. It is a policy: a fixed arithmetic rule that turns probabilities into
a number between nought and one, built from clipping, scaling and thresholds.

Two modes.

**SAFE** is long-only and never flat by default. It holds a baseline of 0.15
and scales up from there:

    conviction    = clip(supportive_regime * dominance_scale(confidence), 0, 1)
    risk_throttle = clip(health * (1 - p_correction)^2, 0, 1)
    target        = 0.15 + 0.85 * conviction * risk_throttle

where `dominance_scale` is the model's confidence mapped through a floor of
0.35 and a span of 0.35. Squaring `(1 - p_correction)` is the exponent
`alpha_hazard = 2.0`: a 30% chance of a correction cuts the modulated part by
about half.

**AGGR** picks a direction as well, and may lever up to 2.0. The thresholds on
the directional score are deliberately asymmetric -- above 0.10 goes long,
below -0.20 goes short -- and they depend on yesterday's direction, so the rule
has hysteresis and does not flip on a marginal day.

**The hard risk-off override** is the only way SAFE reaches zero. Four
conditions must hold at once: the probability of the SHOCK state is at least
0.70, the positive regimes together are at most 0.30, the correction
probability is at least 0.65, and at least one of three confirmations -- the
50-day trend score at or below zero, the band position at or below 0.35, or a
SHOCK label held with confidence at least 0.60.

**Smoothing.** Exposure may move at most 0.10 per day in normal operation and
0.50 per day when risking off: the rule de-risks five times faster than it
re-risks, which is a deliberate asymmetry and not a tuning artefact.

**The series is computed day by day**, each day using only yesterday's exposure
and direction. On this point the code is honest by construction: there is no
way for a later day to affect an earlier one.

**Seventeen named constants**, every one chosen by hand, plus the four
confirmation thresholds inside the override. None is derived from anything and
none is recorded elsewhere.

## What would count as an answer

Not recorded, and nothing in the code computes it. Reconstructing what it would
have to be:

An exposure rule is worth having only against an alternative. The alternatives
that cost nothing are holding the baseline 0.15 every day, holding 1.0 every
day, and a rule of thumb such as "flat while volatility is above its median".
Beating those would have to be shown on days the rule never saw, after costs,
on more than one stretch of market -- and with the same comparison run on
shuffled inputs, because seventeen hand-set constants will fit a single history
whether or not they mean anything.

## Changes to the method after looking

Not recorded.

## Where it stands

**This is the one with the least behind it, and it is the one that looks most
like an answer.** It outputs a number between nought and one, per day, which a
reader would naturally take as advice. Behind that number:

- **Nothing was ever measured.** There is no backtest, no comparison, no return
  series, no drawdown, not one evaluation of any kind anywhere in the code. The
  words sharpe, drawdown, benchmark and buy-and-hold do not appear.
- **Both inputs are unvalidated.** The regime probabilities come from a model
  fitted on the whole price history including the future, so its confidence is
  not earned; the hazard probabilities come from a model that was never scored.
  A policy is at best as good as what it is fed, and these two are an artefact
  and an unknown.
- **The constants are a free parameter count of seventeen.** With that many
  knobs and one history, any shape can be drawn. Nothing here says they were
  tuned -- and nothing says they were not.

So the honest reading is that this is a well-formed intention, not a result,
and it should not be mistaken for a position on what to hold.

**The first job for whoever picks this up** is not this file. It is the two
upstream drafts, in order: the regime labels have to be earned on a
walk-forward schedule, and the hazard probabilities have to be scored against a
baseline. Only then is there anything to combine. After that, the cheapest
useful commit here is the comparison above -- the three alternatives and the
shuffled-input check -- before a single constant is touched.
