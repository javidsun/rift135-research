# Research architecture: data, calibration, five-model governance and text research (2026-11-01)

Status: **PROPOSED / DOCUMENTATION ONLY**. This file is not proof of implementation or trading readiness.

## Boundaries
- NASDAQ AI owns the four baseline model families: Logistic Regression, XGBoost, LightGBM and Random Forest, the ensemble and decision engine.
- RIFT-135 owns SUN research. SUN is an independent fifth *candidate*; its current SUN Market-Only v0.1 checkpoint does **not** implement a financial SLM or teacher-student distillation.
- Only 1/3/5 **trading sessions**; SUN stays `SHADOW_ONLY`, `ensemble_weight=0`, `execution_eligible=false`. No live orders.
- 2025+ research holdout remains sealed absent explicit approval. Preserve original Masters, receipts and historical experiments byte-for-byte.

## Local storage proposal (not current inventory)
```
NASDAQ_AI_STORAGE/
  archives/              # immutable original Masters
  datasets/raw/historical/
  datasets/raw/realtime/ # provider,event_time,received_at,ingest_id
  datasets/validated/    # immutable normalized datasets and quality outcomes
  datasets/features/     # versioned, point-in-time-safe features
  datasets/text/         # licensed source docs, publication/retrieval times
  predictions/           # immutable model outputs and schema versions
  outcomes/              # targets only after horizon matures
  calibration/datasets/  # chronologically independent observations
  calibration/artifacts/ # model/horizon-specific calibration artifacts
  calibration/monitoring/
  models/nasdaq/         # four model families (references, not Git binaries)
  models/sun/            # SUN candidates (references, not Git binaries)
  experiments/           # evaluation reports and negative controls
  registry/              # model, dataset, feature, artifact lineage
  manifests/             # sha256 and source receipts
```
Not a mandate to move existing files. First run a read-only inventory, confirm hashes and provenance, then implement versioned migration with rollback. Keep private licensed raw feeds, checkpoint binaries, credentials and Master archives out of GitHub.

## Online flow
Provider capture -> append-only raw events -> timestamp/quality checks -> causal features -> four independent baseline families plus independent SUN adapter -> model-specific calibrated predictions -> active four-model decision engine; SUN forecasts stored exclusively in shadow comparison -> realized outcome labels on maturity -> monitoring -> separately approved recalibration/retraining candidate.

Log `event_time`, `received_at`, provider, exchange session/timezone, instrument, feature cutoff, decision time, code/config commit, dataset/feature/target/calibrator/model IDs, forecast timestamp and hash. Enforce actual availability as of decision, not merely publication date. Labels only mature after the relevant 1/3/5 sessions; purge/embargo overlapping observations and fit calibrators on disjoint chronological observations. Calculate gross and cost-aware net performance separately (quotes, fees, spread, slippage, dividends where applicable). Monitoring alone never automatically swaps weights.

## LLM / SLM research decision
- **Near term:** optional offline/async LLM extraction of text evidence from timestamped SEC filings, earnings calls and licensed news: entities, events, numeric facts with units, fiscal period, evidence offsets, uncertainty and document-level citations. Deterministic financial ratios and technical indicators must come from verified tabular data and code, **not LLM-generated numbers**.
- **Do not** put unvalidated LLM-generated trade recommendations or unrestricted LLM inference in the latency-critical 09:35 path.
- **Baselines first:** rule-based extraction, simple sentiment/FinBERT-class encoder subject to license, then external LLM teacher, then candidate student. Compare on temporally isolated manually labeled test sets and downstream out-of-sample lift, not fluency alone.
- **Teacher-student distillation is a later experiment**, not an already trained SUN component. Teacher outputs are hypotheses / soft labels, not ground truth. Keep gold human/source-verified labels separate; time-stamp teacher version, prompts, inputs, outputs, cost, privacy/license conditions and retrieval cutoff. Distill a narrow extraction/classification task via LoRA/QLoRA only if cost/latency/privacy justify it and measured accuracy is non-inferior. Avoid backdating contemporary model world-knowledge into historical predictions.
- Teacher/student may aid a future SUN text feature branch, but this is a proposed SUN vNext research module and **does not change the current five-model boundary**.

## Acceptance gates
1. Inventory storage: actual paths, counts, SHA-256, missing references and verified rights.
2. Schema contracts for raw events, point-in-time text, features, predictions, matured outcomes, calibration and registries.
3. Causal backtests with 1/3/5 sessions, train/calibration/test separation, purging, explicit comparison to original four families, confidence intervals and negative controls.
4. Text task quality and provenance gate: citation-backed extraction, numerical consistency, null handling, event and availability timestamps, adversarial leakage checks and licensing.
5. Distillation gate: teacher-versus-small-baseline-versus-student comparisons and local resource profiling, with reproducible datasets/prompts and no holdout unlocking.
6. No SUN ensemble promotion without independently reviewed scientific and execution gates.

This document describes architecture and research policy, not a claim that ingestion, feature stores, calibration monitoring, an SLM or new training artifacts already exist.
