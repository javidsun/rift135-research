# ADR-0038: Separate risk magnitude forecaster from directional alpha
Status: ACCEPTED FOR RESEARCH ONLY — NOT FOR TRADING
Date: 2026-10-27
Context: v0.37 directional stock selection failed 12/12 FDR trials. We preregistered three distinct Stage32 protocols before scoring.
Decision: Retain evidence that a simple two-feature Ridge predicts absolute future return magnitude better than ticker mean and calibrated vol20. Keep trade decision NO-GO: no evidence of net alpha, quotes, verified PIT macro release time, or fresh holdout validation.
Alternatives: promote risk model as alpha (REJECTED); retrain until p<0.05 (REJECTED); discard negative directional results (REJECTED).
Controls: train-only scaling, temporal folds, horizon-aware label maturity, per-date HAC tests, BH within family, 2025+ holdout lock.
Risk: repeated model families on same development period inflate the discovery rate across stages; Stage32-specific q-values don't solve study-wide multiple discovery. Future independent validation required.
