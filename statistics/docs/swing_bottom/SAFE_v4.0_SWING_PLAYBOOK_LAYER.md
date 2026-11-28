# SAFE v4.0 Swing Playbook Layer

## Purpose

- maps decision states into human-readable operational playbook interpretations
- remains structural: no orders, entries, exits, position sizing, or PnL logic
- designed for dashboard and daily-report interpretation

## Playbook Labels

- `ACCUMULATION_WATCH`: buy-side swing-low opportunity is structurally favored; monitor, not a trade trigger
- `DISTRIBUTION_WATCH`: sell-side swing-high opportunity is structurally favored; monitor, not an exit rule
- `HIGH_CONFLICT`: buy and sell timing overlap; mixed structure requires caution
- `TRANSITION_WATCH`: timing is forming or resolving, but clarity is not sufficient
- `NO_ACTION`: no clear swing-timing edge

## Mapping Logic

- uses `decision_state`, promoted buy/sell timing scores, `edge_clarity_score`, `conflict_score`, and state persistence
- clear buy/sell decision states map to watch labels only when clarity is sufficient and conflict is controlled
- conflict and unclear decision states become explicit caution labels
- neutral states become inactivity labels, with persistent neutral periods marked as very-low attention

## Playbook Prevalence And Quality

- `ACCUMULATION_WATCH`: share `0.111`, avg run `1.42` days, buy-zone 5% `0.544`, sell-zone 5% `0.003`, clarity `0.342`, conflict `0.163`
- `DISTRIBUTION_WATCH`: share `0.184`, avg run `1.82` days, buy-zone 5% `0.014`, sell-zone 5% `0.518`, clarity `0.381`, conflict `0.160`
- `HIGH_CONFLICT`: share `0.071`, avg run `1.42` days, buy-zone 5% `0.371`, sell-zone 5% `0.200`, clarity `0.077`, conflict `0.310`
- `TRANSITION_WATCH`: share `0.421`, avg run `1.87` days, buy-zone 5% `0.236`, sell-zone 5% `0.217`, clarity `0.199`, conflict `0.195`
- `NO_ACTION`: share `0.214`, avg run `2.03` days, buy-zone 5% `0.039`, sell-zone 5% `0.131`, clarity `0.098`, conflict `0.112`

## Decision-State Mapping

- `ACCUMULATION_WATCH` <- `BUY_SETUP`: `377` rows
- `DISTRIBUTION_WATCH` <- `SELL_SETUP`: `623` rows
- `HIGH_CONFLICT` <- `CONFLICT_OVERLAP`: `240` rows
- `NO_ACTION` <- `NEUTRAL_NO_EDGE`: `725` rows
- `TRANSITION_WATCH` <- `TRANSITION_UNCLEAR`: `981` rows
- `TRANSITION_WATCH` <- `BUY_SETUP`: `334` rows
- `TRANSITION_WATCH` <- `SELL_SETUP`: `111` rows

## Current Row

- date: `2026-11-28`
- close: `59539.15`
- decision state: `CONFLICT_OVERLAP`
- playbook label: `HIGH_CONFLICT`
- attention: `high`
- note: Buy and sell timing are both elevated; mixed structure, avoid single-sided interpretation.

## Interpretive Usefulness

- the playbook layer adds stable human-readable bias, attention level, and note fields on top of raw decision states
- it separates watch states from caution states and inactivity states without creating trade mechanics
- this layer is suitable for dashboard review and daily structural interpretation; later strategy work must validate any operational use separately
