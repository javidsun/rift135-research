# ADR-0025: Separate split-only normalized price/labels from corporate-action-complete returns
**Decision 2026-10-26 — Accepted for RESEARCH-ONLY**

## Problem
Historical Alpaca SIP prices are RAW. Naive cross-session changes generate spurious price collapses on stock splits. Dividend and issuer spin-off detail is not yet fully sourced.

## Decision
Maintain original raw SIP archives unchanged. Ingest issuer-documented split ratios and first split-adjusted trading dates. Build observed RTH last-minute close panels over authoritative exchange calendar. Correct returns for intervening splits only. Name all output fields `split_only`, display a retrospective reference share basis separately, and never introduce post-decision future split factors into dated predictors. Strict quality gate for <98% observed minutes or missing last bar; null targets when endpoints fail or future sessions absent. No missing bar interpolation.

## Alternatives
- Request Alpaca `adjustment=all`: correct future option but requires account's credentials and independent hash/validation, unavailable in this environment.
- Naive return from raw closes: rejected due fabricated ~90% split-day losses.
- Backward-adjust all history and call it a PIT feature: rejected due lookahead in representation.
- Fill holes: rejected due data fabrication.

## Consequences
21,868 symbol-sessions retain all split-only labels. These are NOT total returns, and close-to-close changes are not executable trade returns. NO-GO on final backtests until dividend/corporate-action coverage and independent reconciliations.
