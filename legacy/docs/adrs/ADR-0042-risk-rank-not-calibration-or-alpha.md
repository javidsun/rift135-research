# ADR-0042 — Risk ranking is not calibrated risk or alpha

Status: Accepted for RIFT-135 research governance, 2026-10-28.

Context: Ridge demonstrated developmental improvements in forecasting absolute return and equal-exposure risk budget. Stage36 preregistered cross-sectional Spearman tests on 2022-2024 only.

Decision: Maintain separate acceptance gates for (a) absolute-return rank ordering, (b) numerical risk magnitude calibration, (c) directional predictive skill, (d) executable net alpha. A significant q-value from repeatedly inspected development folds cannot be promoted to independent validation. Preserve 2025+ consumed status and forbid re-scoring. Record 2022 underprediction as calibration risk. No live trading.

Alternatives rejected: Calling Spearman rank skill "calibrated", tuning thresholds after the dev result, reusing 2025+ consumed holdout as fresh confirmation, or treating synthetic 5/10/25 bps as observed transaction costs.

Consequences: New forward PIT quote/dividend data required; RIFT-135 stays NO-GO for real trading.
