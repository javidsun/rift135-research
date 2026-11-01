# ADR-0036 — Versioned ALFRED output-type correction and lossless ingestion
**Status:** ACCEPTED for research/quarantine ingestion; NOT ACCEPTED for trading features. **Date:** 2026-10-26.

## Context
RIFT-135 v0.35 used `output_type=3` while parsing row-based output-type-1 keys (`date`, `value`, `realtime_start`, `realtime_end`), causing `missing required vintage fields` on real API. Authenticated request for output_type 1 on user Mac returned 1,771 rows across five series.

## Decision
Use `output_type=1` only with explicit type check; accept any interval overlapping the requested realtime window (including starts predating request), not merely intervals starting within. Preserve all source JSON/receipts/CSV and original upload ZIP; block any downgrade of quarantine. Keep v0.35 code immutable; add `fetch_evidence_v036.py` and regression tests.

## Considered alternatives
A: Write a separate `output_type=3` parser (more complexity, not needed for current data); B: no raw file persistence (rejected due non-auditability); C: pretend daily realtime period proves 09:35 availability (rejected as lookahead).

## Tradeoffs / consequences
Output type 1 may repeat observations across revision intervals and is not a unique release-events table. Higher data volume; must reconcile and handle missing/period overlap. BLS release timestamps and pre-release expectations remain separate acquisition tasks. No change to model or trading gates.
