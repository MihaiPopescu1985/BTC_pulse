# SAFE v4.0 Minimal Rule Layer

## Purpose

This layer translates operational states into explicit structural permissions, waits, blocks, and invalidations. It does not define order execution, entries/exits, stops, position sizing, portfolio logic, PnL, or backtests.

## Inputs

- Source: `out/swing_bottom/strategy_translation_layer.csv`
- Uses: operational state, operational bias, readiness flag, caution flag, invalidation flag, stand-aside flag, and operational-state persistence.

## Rule Taxonomy

- `LONG_ELIGIBLE`: active long context with readiness, no caution, long bias, and operational-state age >= 1 day.
- `SELL_ELIGIBLE`: active sell/de-risk context with readiness, no caution, sell bias, and operational-state age >= 1 day.
- `AWAIT_CONFIRMATION`: context exists but eligibility or persistence requirements are not satisfied.
- `BLOCKED_BY_CONFLICT`: conflict/stand-aside structure blocks directional action.
- `BLOCKED_NO_EDGE`: no structural edge is present.
- `INVALIDATED`: a previously favorable context has broken.

## Rule-State Summary

| rule_state | row_count | row_share | avg_run_length_days | buy_zone_5_rate | sell_zone_5_rate | avg_clarity | avg_conflict | block_action_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AWAIT_CONFIRMATION | 1576.000 | 46.5% | 2.101 | 24.9% | 21.1% | 0.206 | 0.194 | 0.0% |
| SELL_ELIGIBLE | 546.000 | 16.1% | 1.722 | 1.1% | 52.6% | 0.390 | 0.157 | 0.0% |
| BLOCKED_NO_EDGE | 449.000 | 13.2% | 2.481 | 2.9% | 11.4% | 0.097 | 0.102 | 100.0% |
| INVALIDATED | 427.000 | 12.6% | 1.014 | 15.0% | 19.0% | 0.133 | 0.168 | 100.0% |
| LONG_ELIGIBLE | 249.000 | 7.3% | 1.311 | 54.6% | 0.4% | 0.367 | 0.159 | 0.0% |
| BLOCKED_BY_CONFLICT | 144.000 | 4.2% | 1.398 | 38.9% | 16.7% | 0.068 | 0.314 | 100.0% |

## Operational Mapping

| rule_state | operational_state | row_count | share_within_rule_state |
| --- | --- | --- | --- |
| AWAIT_CONFIRMATION | WAIT_CONFIRMATION | 1576 | 100.0% |
| BLOCKED_BY_CONFLICT | STAND_ASIDE_CONFLICT | 144 | 100.0% |
| BLOCKED_NO_EDGE | STAND_ASIDE_NO_EDGE | 449 | 100.0% |
| INVALIDATED | CONTEXT_INVALIDATED | 372 | 87.1% |
| INVALIDATED | LONG_CONTEXT_ACTIVE | 28 | 6.6% |
| INVALIDATED | SELL_CONTEXT_ACTIVE | 27 | 6.3% |
| LONG_ELIGIBLE | LONG_CONTEXT_ACTIVE | 249 | 100.0% |
| SELL_ELIGIBLE | SELL_CONTEXT_ACTIVE | 546 | 100.0% |

## Transition Logic

The intended progression is blocked/no-edge -> await confirmation -> eligible. Eligible contexts can revert to await confirmation or become invalidated when the operational layer detects conflict, no edge, or a broken prior context. This is a permission/block layer only; it deliberately stops before trade construction.

## Latest Rule State

- Date: `2026-11-28`
- Rule state: `BLOCKED_BY_CONFLICT`
- Long permission: `0`
- Sell/de-risk permission: `0`
- Block action: `1`
- Note: Directional action is blocked by conflicting buy/sell timing.

## Interpretation

The rule layer is a meaningful bridge toward later strategy design because it separates structural permission from confirmation, block, and invalidation. It remains non-executable: permission means a later strategy may consider that side, not that the system should place an order.

## Output Files

- `out/swing_bottom/rule_layer.csv`
- `out/swing_bottom/rule_layer_summary.csv`
