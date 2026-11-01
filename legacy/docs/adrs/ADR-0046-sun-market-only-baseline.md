# ADR-0046 — Build SUN v0.1 as a small, separate, market-only shadow model
Date: 2026-10-29. Status: accepted for this user-authorized research experiment only.

SUN is the fifth NASDAQ forecast source, evolved from RIFT research. RIFT remains the independent research Master; this release does not merge Masters. Preserve all old files including old RIFT/AEF-T names as history. The current user-approved name is SUN.

Decision: QQQ only, 12 prior-session market features, 8 tanh encoder units, 3 sigmoid directional outputs, separate 3 softplus absolute-return outputs. 158 learned parameters, full-batch Adam, fixed seed/epochs, L2 regularization. This is an engineering baseline, NOT evidence of mathematically novel architecture. Approximately 1,200 daily labeled rows do not justify a large transformer. Financial SLM, teacher distillation, graph, fusion and policy RL are contracts/blocked modules, not fabricated inputs.

Target is explicitly changed from prior cross-sectional excess-return / next-open studies to QQQ 09:35-minute OPEN proxy through h-th regular-session close, h=1/3/5. Only prior-session bars enter features. Compare all four standard families on this same new target and cohort; do not compare Stage39 MAE as though target/universe/timing were identical. This change is within the user's requested predeclared target experiment, not a replacement of system-wide historical target definitions.

Train-only scaler, chronological training, separate prior-half-year calibration, yearly validation 2022/23/24, label-end purging plus five-origin embargo. Fixed hyperparameters, no tuning to reported evaluation results. Calibration may hurt and raw remains default. Final checkpoint train through 2024H1 and calibration in H2 has no independent final-model score.

Alternatives: pure linear multihead network (smaller but no nonlinear encoder); larger temporal transformer (not justified by independent sample count); cross-sectional 11-stock training (would require careful survivorship and split handling); text/graph training (blocked by provenance). None silently replaces the four-model system.

Observed result: directional Brier worse than fixed 0.5 on all horizons; permutation control also has lower Brier. Reject directional promotion. Risk MAE is lower than mean/Vol20 on reused development data only. No new alpha, RL readiness or total-return claim. Keep weight zero.

Historical OHLCV reconstructed in 2026 lacks original arrival/revision vintages: computational causality tests PASS, full historical PIT provenance remains BLOCKED. No 2025+ observations were parsed by training/scoring pipelines. Initial whole-ZIP CRC and extraction did decode older archive members at filesystem level; this procedural deviation is recorded, not falsely described as zero holdout decoding.
