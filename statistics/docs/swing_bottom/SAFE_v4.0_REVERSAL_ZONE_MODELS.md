# SAFE v4.0 Reversal Zone Models

## Targets

- buy primary target: `buy_zone_within_5pct_above_low`
- buy stricter target: `buy_zone_within_3pct_above_low`
- sell primary target: `sell_zone_within_5pct_below_high`
- sell stricter target: `sell_zone_within_3pct_below_high`

## Leakage Exclusions

- excluded all columns with prefixes: `next_`, `containing_`, `buy_zone_`, `sell_zone_`, `dist_to_current_`, `current_confirmed_`
- excluded exact label/bookkeeping columns: `date`, `row_is_in_confirmed_down_swing`, `row_is_in_confirmed_up_swing`
- excluded raw date helpers: `last_confirmed_pivot_date`, `current_leg_start_date`
- excluded confirmed-pivot price helpers: `current_leg_start_price`, `last_confirmed_pivot_price`
- retained causal feature count: `90`
- raw causal candidate count before train-constant filtering: `93`

## Leakage Fix Pass

- removed `current_leg_start_price` and `last_confirmed_pivot_price` from the model inputs
- these fields are too close to confirmed-swing bookkeeping and make the baseline less trustworthy as a causal reversal detector
- the results below should be treated as the corrected baseline for the current reversal-zone pipeline

## Chronological Split

- train: `2373` rows, `2017-08-17` -> `2024-02-14`
- validation: `509` rows, `2024-02-15` -> `2025-07-07`
- test: `509` rows, `2025-07-08` -> `2026-11-28`

## Buy Model Row Metrics

- validation ROC AUC: `0.817`
- validation PR AUC: `0.395`
- validation Brier: `0.202`
- validation Log loss: `0.588`
- validation Precision / Recall / F1: `0.350` / `0.835` / `0.494`
- test ROC AUC: `0.731`
- test PR AUC: `0.451`
- test Brier: `0.247`
- test Log loss: `0.721`
- test Precision / Recall / F1: `0.444` / `0.811` / `0.574`

## Sell Model Row Metrics

- validation ROC AUC: `0.766`
- validation PR AUC: `0.472`
- validation Brier: `0.296`
- validation Log loss: `0.838`
- validation Precision / Recall / F1: `0.365` / `0.913` / `0.522`
- test ROC AUC: `0.789`
- test PR AUC: `0.541`
- test Brier: `0.294`
- test Log loss: `0.847`
- test Precision / Recall / F1: `0.405` / `0.967` / `0.571`

## Top-Bucket Quality

- buy test top 10% primary / strict hit rate: `0.451` / `0.314`
- buy test top 10% avg distance to low: `0.114`
- sell test top 10% primary / strict hit rate: `0.569` / `0.451`
- sell test top 10% avg distance to high: `0.050`

## Swing-Level Capture

- buy threshold swing count / captured / rate: `48.000` / `46.000` / `0.958`
- buy top-decile captured / rate: `17.000` / `0.354`
- buy avg first-signal distance to low: `0.072`
- sell threshold swing count / captured / rate: `48.000` / `48.000` / `1.000`
- sell top-decile captured / rate: `17.000` / `0.354`
- sell avg first-signal distance to high: `0.055`

## Most Important Coefficients

### Buy

- `numeric__run_magnitude_up`: `-2.4805`
- `numeric__r1`: `-1.2987`
- `numeric__ONCHAIN_DOMINANCE`: `-1.1775`
- `numeric__atr`: `1.0960`
- `numeric__band_hi`: `-0.8556`
- `numeric__E_target_safe`: `-0.8401`
- `categorical__live_swing_direction_down`: `0.8122`
- `numeric__return_accel`: `0.8030`

### Sell

- `numeric__r1`: `1.0493`
- `numeric__band_w`: `0.8159`
- `numeric__P_REBOUND_10D_CAL`: `-0.7247`
- `categorical__live_swing_direction_up`: `0.6815`
- `numeric__return_accel`: `-0.5990`
- `numeric__downside_semi_vol`: `0.5858`
- `categorical__live_swing_direction_unknown`: `-0.5759`
- `numeric__ewma_vol`: `-0.5501`

## Interpretation

- the baseline asks whether the retained causal feature surface can score good-enough reversal zones rather than exact pivots
- buy and sell should be read separately because late-down-swing and late-up-swing structure are not symmetric in BTC
- the 5% primary targets are the operational training targets; the 3% labels are stricter alignment checks on the same scored rows
- swing capture rate matters more than row-level classification alone because later use will care about capturing many swings, not every row inside a zone
- this corrected baseline should be judged more on whether swing capture and top-bucket quality remain useful after the leakage fix than on matching the earlier raw scores
