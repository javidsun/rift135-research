# RIFT-135 research rules — v0.29

1. RIFT-135 only, predictions/trading for 1, 3, 5 trading sessions; no longer horizons.
2. Preserve one canonical Master; append prior members without rewriting or hiding results.
3. Use **only ex-ante-known** features to create the inference universe; do not drop prediction requests based on existence of future labels.
4. Score any missing future outcomes as unknown/censored; report denominator and coverage for every strategy and baseline.
5. Training labels may require target availability; fit only on past folds with >=5-session purge; test prediction availability must be independent of target availability.
6. Distinguish close-to-close directional Brier from next-open-to-open trade proxy; never equate them.
7. Corporate adjustments currently split-only and no true fill/spread/dividends; do not label PnL "realized".
8. Two new independent evidence conditions for trading: first public event source/vintage as of decision time, and actual bid/ask and corporate actions validated; plus untouched forward period.
9. All 43 regression checks must pass; positive/negative/unpriced paths kept for audit.
10. Never select a strategy's best horizon/model/cost using the same period then report confirmatory p-values for that choice. Statistical BH q-values within current family do not cure prior research selection.
11. All pre-existing user decisions/assistant corrections remain traceable in historical rules; do not replace them with untested assumptions.
