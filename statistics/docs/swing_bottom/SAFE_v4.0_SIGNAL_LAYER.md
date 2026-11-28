# SAFE v4.0 Signal Realization Layer

## Purpose

This layer converts calibrated rule permissions into discrete structural signal events. It does not define execution, entries/exits, stops, position sizing, portfolio logic, PnL, or backtests.

## Inputs

- Source: `out/swing_bottom/rule_layer.csv`
- Uses: rule state, permission flags, confirmation flag, invalidation flag, block flag, and prior signal context.

## Signal Taxonomy

- `LONG_SIGNAL_NEW`: first day of a realized long-side signal context.
- `LONG_SIGNAL_ACTIVE`: continuation of an already-realized long-side signal context.
- `SELL_SIGNAL_NEW`: first day of a realized sell/de-risk signal context.
- `SELL_SIGNAL_ACTIVE`: continuation of an already-realized sell/de-risk signal context.
- `SIGNAL_INVALIDATED`: a previously active signal context is explicitly invalidated.
- `NO_SIGNAL`: no discrete signal event is active.

## Signal-State Summary

| signal_state | row_count | row_share | avg_run_length_days | buy_zone_5_rate | sell_zone_5_rate | avg_clarity | avg_conflict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NO_SIGNAL | 2440.000 | 72.0% | 5.115 | 20.4% | 18.6% | 0.170 | 0.180 |
| SELL_SIGNAL_NEW | 317.000 | 9.3% | 1.000 | 1.3% | 53.0% | 0.384 | 0.155 |
| SELL_SIGNAL_ACTIVE | 229.000 | 6.8% | 1.847 | 0.9% | 52.0% | 0.397 | 0.160 |
| LONG_SIGNAL_NEW | 190.000 | 5.6% | 1.000 | 55.3% | 0.0% | 0.364 | 0.158 |
| SIGNAL_INVALIDATED | 156.000 | 4.6% | 1.000 | 17.9% | 21.8% | 0.129 | 0.184 |
| LONG_SIGNAL_ACTIVE | 59.000 | 1.7% | 1.283 | 52.5% | 1.7% | 0.378 | 0.165 |

## Signal Context Runs

| signal_side | avg_context_run_length_days | context_run_count |
| --- | --- | --- |
| long | 1.311 | 190.000 |
| sell | 1.722 | 317.000 |

## Rule-State Mapping

| signal_state | rule_state | row_count | share_within_signal_state |
| --- | --- | --- | --- |
| LONG_SIGNAL_ACTIVE | LONG_ELIGIBLE | 59 | 100.0% |
| LONG_SIGNAL_NEW | LONG_ELIGIBLE | 190 | 100.0% |
| NO_SIGNAL | AWAIT_CONFIRMATION | 1576 | 64.6% |
| NO_SIGNAL | BLOCKED_BY_CONFLICT | 144 | 5.9% |
| NO_SIGNAL | BLOCKED_NO_EDGE | 449 | 18.4% |
| NO_SIGNAL | INVALIDATED | 271 | 11.1% |
| SELL_SIGNAL_ACTIVE | SELL_ELIGIBLE | 229 | 100.0% |
| SELL_SIGNAL_NEW | SELL_ELIGIBLE | 317 | 100.0% |
| SIGNAL_INVALIDATED | INVALIDATED | 156 | 100.0% |

## Event Logic

The state machine emits `*_SIGNAL_NEW` only when an eligible context starts. Consecutive eligible days on the same side become `*_SIGNAL_ACTIVE`, not repeated new events. `SIGNAL_INVALIDATED` is emitted only when a previously active signal context is followed by explicit invalidation. Awaiting, blocked, or no-edge rows otherwise become `NO_SIGNAL`.

## Latest Signal State

- Date: `2026-11-28`
- Signal state: `NO_SIGNAL`
- Signal side: `none`
- Long event: `0`
- Sell event: `0`
- Invalidation event: `0`
- Note: Rule layer blocks signal realization.

## Interpretation

This is the first bridge from structural permission into discrete signal events. It is useful for later strategy construction because it separates onset, continuation, invalidation, and absence of signal. It remains non-executable: signal events are structural markers, not orders.

## Output Files

- `out/swing_bottom/signal_layer.csv`
- `out/swing_bottom/signal_layer_summary.csv`
