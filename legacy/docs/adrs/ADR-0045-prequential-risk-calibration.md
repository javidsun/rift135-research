# ADR-0045 — Reject naive global historical risk rescaling

**Status:** Accepted for research governance; no trading authorization. **Date:** 2026-10-29.

## Context
Stage36 established dev-only rank gains for Ridge absolute-move forecasts, but calibration drift remained. Stage39 preregistered a global past-only multiplicative scale on 2022 for 2023 and on 2022+2023 for 2024, with a five-session year-end embargo.

## Decision
Do **not** promote this multiplicative calibrator. Across 1/3/5 sessions it worsens pooled MAE versus frozen raw Ridge, in both 2023 and 2024. All six primary acceptance gates fail. Keep raw Ridge as the reference risk candidate, not a production model. No search for a more favorable scale on the same repeated data in this release.

## Alternatives considered
No correction; isotonic regression; rolling-window calibration; regime-conditional scaling; quantile regression. Only fixed global scaling was tested here; alternatives remain hypotheses and require separate preregistration and fresh evaluation.

## Consequences
Risk ranking is not magnitude calibration. Nonstationarity is a concrete failure mode. Require independent forward data before calibration promotion. Real-money trading remains NO-GO.
