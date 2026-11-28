# SAFE v4.0 Strategy Translation Layer

## Purpose

This layer translates the promoted playbook into operational structural states: active context, waiting, conflict, no edge, and invalidation. It does not define orders, entries, exits, stops, position sizing, portfolio rules, PnL, or backtests.

## Inputs

- Source: `out/swing_bottom/swing_playbook_layer.csv`
- Uses: playbook label, attention level, edge clarity, conflict score, buy/sell timing spread, and playbook persistence fields.

## Operational Taxonomy

- `LONG_CONTEXT_ACTIVE`: `ACCUMULATION_WATCH` with high attention, clarity >= 0.30, conflict <= 0.22, and buy-dominant spread >= 0.15.
- `SELL_CONTEXT_ACTIVE`: `DISTRIBUTION_WATCH` with high attention, clarity >= 0.30, conflict <= 0.24, and sell-dominant spread <= -0.15.
- `WAIT_CONFIRMATION`: directional or transition context exists, but active-context requirements are not met.
- `STAND_ASIDE_CONFLICT`: high conflict/overlap invalidates directional interpretation.
- `STAND_ASIDE_NO_EDGE`: no structural edge is present.
- `CONTEXT_INVALIDATED`: a previously favorable context breaks into conflict/no-edge or flips to the opposite side.

## Operational-State Summary

| operational_state | row_count | row_share | avg_run_length_days | buy_zone_5_rate | sell_zone_5_rate | avg_clarity | avg_conflict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| WAIT_CONFIRMATION | 1576.000 | 46.5% | 2.101 | 24.9% | 21.1% | 0.206 | 0.194 |
| SELL_CONTEXT_ACTIVE | 573.000 | 16.9% | 1.752 | 1.0% | 52.4% | 0.390 | 0.156 |
| STAND_ASIDE_NO_EDGE | 449.000 | 13.2% | 2.481 | 2.9% | 11.4% | 0.097 | 0.102 |
| CONTEXT_INVALIDATED | 372.000 | 11.0% | 1.000 | 12.9% | 18.3% | 0.098 | 0.172 |
| LONG_CONTEXT_ACTIVE | 277.000 | 8.2% | 1.307 | 54.9% | 0.4% | 0.365 | 0.158 |
| STAND_ASIDE_CONFLICT | 144.000 | 4.2% | 1.398 | 38.9% | 16.7% | 0.068 | 0.314 |

## Playbook Mapping

| operational_state | playbook_label | row_count | share_within_state |
| --- | --- | --- | --- |
| CONTEXT_INVALIDATED | HIGH_CONFLICT | 96 | 25.8% |
| CONTEXT_INVALIDATED | NO_ACTION | 276 | 74.2% |
| LONG_CONTEXT_ACTIVE | ACCUMULATION_WATCH | 277 | 100.0% |
| SELL_CONTEXT_ACTIVE | DISTRIBUTION_WATCH | 573 | 100.0% |
| STAND_ASIDE_CONFLICT | HIGH_CONFLICT | 144 | 100.0% |
| STAND_ASIDE_NO_EDGE | NO_ACTION | 449 | 100.0% |
| WAIT_CONFIRMATION | ACCUMULATION_WATCH | 100 | 6.3% |
| WAIT_CONFIRMATION | DISTRIBUTION_WATCH | 50 | 3.2% |
| WAIT_CONFIRMATION | TRANSITION_WATCH | 1426 | 90.5% |

## Transition Logic

The layer is intentionally state-machine-like. Favorable playbook states move into `WAIT_CONFIRMATION` first unless clarity and spread are strong enough for an active context. Active contexts can fall back to wait, stand aside, or `CONTEXT_INVALIDATED` when conflict rises, the edge disappears, or the opposite side becomes dominant. This captures forming, active, conflicted, and absent context without turning the layer into execution logic.

## Latest State

- Date: `2026-11-28`
- Operational state: `STAND_ASIDE_CONFLICT`
- Operational bias: `mixed`
- Note: Buy and sell timing conflict; stand aside from directional interpretation.

## Interpretation

This layer is a useful bridge from human-readable playbook labels toward later strategy design because it separates permission, deferral, caution, and invalidation. It should be treated as a structural translation layer only. Later strategy work can consume these states, but this report makes no claim about tradability or execution performance.

## Output Files

- `out/swing_bottom/strategy_translation_layer.csv`
- `out/swing_bottom/strategy_translation_summary.csv`
