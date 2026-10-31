# ADR-0035 — Explicit acquisition prerequisites and immutable evidence
**Status:** ACCEPTED FOR RIFT-135 research infrastructure only. **Date:** 2026-10-26.

## Context
External HTTP DNS unavailable in current container. Official ALFRED JSON requires API key; Alpaca stock quote history requires account credentials; Estimize and LSEG historical point-in-time data have licensing restrictions. Existing June 2024 FRED-MD snapshot cannot be used as contemporaneous historical vintage.

## Decision
Ship keyless deterministic parsers and mock tests, a source-access registry, and archived source bytes only upon *actual successful fetch*. Keep secrets as environment variables and never in ZIP, YAML, receipts, or logs. No observed downloads if gate is blocked. No internal merger between RIFT135 and NASDAQ AI.

## Consequences
Positive outcome is reproducible evidence-readiness, not a market-forecasting claim. Next required operation is authenticated network execution, followed by genuine data and time-aware joins, not further uninformed calibration search.
