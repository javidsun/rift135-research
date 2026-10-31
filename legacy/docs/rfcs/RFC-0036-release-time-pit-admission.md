# RFC-0036 — ALFRED release-time and first-print PIT promotion protocol
**Status:** PROPOSED; NOT EXECUTED. **Date:** 2026-10-26.

## Input evidence
RIFT135 v0.36 has 1,771 validated row revisions for 5 series in archive, with no source-proven intraday release-time or pre-release consensus snapshots.

## Proposed admission pipeline
1. Map each observation month and economic event to immutable BLS/FED official first release: source document, publication/embargo ET date/time, calendar anomalies, timezone DST, fetched UTC hash.
2. Reconcile ALFRED first valid observation at date-level with contemporaneous first-print release as of the target decision time; reject revised-value substitutions.
3. For CPI and payroll surprises, acquire independent consensus vintage with `forecast_created_at < release_time` and permitted backtest/redistribution license. No synthetic or retrospectively reconstructed consensus.
4. Keep per-event `known_at_utc`, `first_public_at_utc`, `available_at_utc`, explicit inference uncertainty. Features may become active *only* when known_at <= market decision time with conservative vendor latency.
5. Walk-forward backtest exactly 1/3/5 sessions under identical costs/ablation; prevent data joins changing locked historical holdout status; log false positives/negatives.

## Required acceptance tests
Exact raw first-print vs release; positive/negative timezone-boundary tests; CPI/NFP holiday/weekend cases; stale revision embargo; pre-release consensus impossibility; 09:35 ET feasibility and 2025+ lock; no bid/ask fill claims.

## Current decision
**NOT ELIGIBLE FOR PIT FEATURES.** No run beyond acquisition integrity QA.
