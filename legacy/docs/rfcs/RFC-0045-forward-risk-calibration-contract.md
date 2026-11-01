# RFC-0045 — Forward risk-calibration evidence contract

**Status:** Proposed. **Date:** 2026-10-29.

## Problem
Past-year risk rescaling does not transfer reliably across market regimes; repeated 2022-24 evaluation is not independent.

## Proposed contract
For every future precommitted 1/3/5-session risk forecast record capture: immutable model/version hash, feature and observation cutoff UTC, prediction timestamp before decision, symbol and corporate-action identifier, predicted absolute return, raw and calibrated risk forecasts, calibration training cutoff, regime state known at decision, vendor evidence receipt hash, matured realized absolute return, and split/dividend provenance. Use a unique decision ID and no after-the-fact modifications.

## Acceptance protocol
Freeze the calibrator and model before any forward outcomes. Compare to raw Ridge, cal_vol20, and static historical symbol prior on the same sealed forward cohort. Predeclare MAE, MSE, bias, underprediction/tail coverage and subgroup stability. Use paired HAC/bootstrap and multiple-testing correction; report the entire family. Distinguish risk-forecast skill from signed net P&L, and require verified quotes/fills for any execution claims.

## Rejection and safety
Reject records with future features, missing timestamps, unverifiable source receipts or immature labels. No policy sizing or RL approval without authenticated action trajectories and support diagnostics. If insufficient sample or costs, report BLOCKED rather than PASS.
