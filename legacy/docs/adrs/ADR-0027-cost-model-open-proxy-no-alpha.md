# ADR-0027 — Research-only next-session open price proxy, fail-closed event gating
Date: 2026-10-26. Status: Accepted for diagnostic research ONLY; live trading prohibited.

## Context
Prior v0.26 produced 109956 probabilities, but these are close-to-close split-only labels, not fill opportunities. Historical bid/ask, dividend and event first-public timestamps unavailable.

## Decision
- Simulate after-close signal at D, hypothetical entry first RTH 1min open at D+1, exit at D+1+h. Never same-day close fill or tick-level feasibility claim.
- Exclude low-quality panel observations; per-symbol nonoverlap, long only, skip QQQ as benchmark instrument.
- Apply static per-side costs [0,2,5,10,25] bps solely for sensitivity. Retain all results, avoid post-test hyperparameter winner claims.
- Reject all 10 income events and 7 supplier links from model features until point-in-time gates are satisfied.

## Alternatives rejected
1. Use the close on signal day as executable fill: lookahead/execution bias.
2. Zero-cost alpha claims from OOS model predictions: not demonstrated.
3. Fill missing event timestamps with SEC acceptance: first-public times may differ.
4. Artificially interpolate missing minutes: would fabricate tradability.

## Consequences
Only scenario-level trade returns are calculable; capital-based portfolio PnL, event value-add, real costs, independent validation remain blocked. Even positive averages do not establish alpha.
