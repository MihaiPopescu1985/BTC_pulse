# SAFE v4.0 Swing Decision Layer

## Purpose

- first structural decision layer on top of the validated swing timing scores
- outputs categorical market/playbook states plus continuous buy/sell support and clarity scores
- no trade rules, execution logic, position sizing, or backtesting are introduced

## Score References

- promoted buy score: `buy_hybrid_weighted_balanced_score` from the validated buy-side hybrid pass
- promoted sell score: `sell_fixed_extreme_timing_score`, retained as the strongest sell-side timing reference
- diagnostic sell score retained: `sell_extreme_timing_score`

## Threshold Calibration

- thresholds are calibrated from train+validation rows only
- buy high / moderate: `0.577` / `0.428`
- sell high / moderate: `0.628` / `0.530`
- directional spread minimum: `0.100`

## State Definitions

- `BUY_SETUP`: buy timing high, sell timing below moderate, and buy score leads by at least the spread threshold
- `SELL_SETUP`: sell timing high, buy timing below moderate, and sell score leads by at least the spread threshold
- `CONFLICT_OVERLAP`: both buy and sell timing are at least moderate
- `NEUTRAL_NO_EDGE`: neither side is moderate
- `TRANSITION_UNCLEAR`: one side is moderate/high but the separation is not clean enough for setup classification

## Continuous Support Columns

- `timing_score_spread = promoted_buy_timing_score - promoted_sell_timing_score`
- `timing_score_intensity = max(buy, sell)`
- `timing_score_overlap = min(buy, sell)`
- `buy_dominance_score = buy * (1 - sell)`
- `sell_dominance_score = sell * (1 - buy)`
- `edge_clarity_score = abs(spread) * (0.5 + 0.5 * intensity)`
- `conflict_score = overlap * intensity`

## State Prevalence And Quality

- `BUY_SETUP`: share `0.210`, avg run `2.10` days, buy-zone 5% `0.502`, sell-zone 5% `0.042`, clarity `0.278`
- `SELL_SETUP`: share `0.216`, avg run `2.07` days, buy-zone 5% `0.034`, sell-zone 5% `0.500`, clarity `0.362`
- `CONFLICT_OVERLAP`: share `0.071`, avg run `1.42` days, buy-zone 5% `0.371`, sell-zone 5% `0.200`, clarity `0.077`
- `TRANSITION_UNCLEAR`: share `0.289`, avg run `1.61` days, buy-zone 5% `0.171`, sell-zone 5% `0.242`, clarity `0.190`
- `NEUTRAL_NO_EDGE`: share `0.214`, avg run `2.03` days, buy-zone 5% `0.039`, sell-zone 5% `0.131`, clarity `0.098`

## Separation Readout

- `BUY_SETUP` buy-zone 5% rate: `0.502` vs `NEUTRAL_NO_EDGE` `0.039`
- `SELL_SETUP` sell-zone 5% rate: `0.500` vs `NEUTRAL_NO_EDGE` `0.131`
- separation should be read structurally: states are intended to clarify timing context, not prove a tradable rule

## Conflict Analysis

- conflict rows: `240`
- conflict live-swing direction mix: `up` `0.621`, `down` `0.379`
- conflict avg buy score: `0.522`
- conflict avg sell score: `0.594`
- conflict/overlap should be treated as a mixed timing state, not as a buy or sell trigger

## Interpretation

- the layer turns independent timing scores into a compact structural state taxonomy
- the continuous support columns preserve nuance when a hard state label is too coarse
- the next step should validate whether these decision states help organize later playbook logic; it should not jump directly to trade execution
