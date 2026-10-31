# RFC-0027 — PIT Economic Graph + Quote-Aware Execution
Status: Research protocol / Blocked for trade approval. Date: 2026-10-26.

## Problem
SIP minute-bar abundance is not the same as economic event timestamp/causal attribution or executable trades. Existing 10 earnings and 7 edges lack first-public and quantitative exposure proof.

## Inputs required (never imputed)
1. Atomic event: stable id, original issuer, source_url, source bytes SHA256, accepted_at, verified first_public_at UTC, ingest_at UTC, revision/supersession, event type, physical economic units and confidence.
2. Point-in-time consensus: observed_before_release, original vintage URL/hash, company accounting period, measure, currency, comparable actuals.
3. Directed graph edge: source/target canonical entity ID, relationship, direction, valid_from/valid_until, disclosure availability_at, exposure weight and units, asof map of instrument ticker.
4. Market quotes and actions: raw SIP quote with timestamp, bid/ask/size, split/spinoff/dividend effective and ex dates, adjusted provider verification.

## Promotion gate
Require ALL: original bytes, verifiable historical public timestamp, ingestion lineage, comparable PIT consensus where surprise used, mapped entities, bounded valid-time graph edge, auditable economics exposure, timestamped entry quotes, corporate action correctness, defined costs and risk budgets. Otherwise quarantine.

## Experimental design
Pre-register only 1/3/5-session horizons, train/event split by time, purge/embargo, entity-aware holdout, no provider-restated revisions in older features, block-bootstrap by event date for correlation, negative controls for unrelated tickers, decoy events and permutations, multiple-testing control. Do not fit/tune using exposed 2022–Sep 2026 holdout. Baselines prevalence, QQQ, price-only; test incremental value only after adequate independent event corpus. PnL must include sizing, fees, spread, market impact and dividends, else report conditional paper metrics.

## Exit criteria
No live-trading permission without a new untouched OOS sample, independent reference prices, event provenance, quote-derived costs and reproducibility. Current status: BLOCKED.
