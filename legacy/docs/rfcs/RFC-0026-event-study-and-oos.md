# RFC-0026: Historical SEC evidence, exploratory event returns, predeclared non-executable OOS diagnostic
**Implemented research diagnostic, 2026-10-26.**

Test fixed 10 prior earnings and all historical seven qualitative NVIDIA supplier relationships. SEC observed acceptance timestamps available for 10; no first-public news validation. Compare future split-only close-to-close 1/3/5 session return relative QQQ at the first available close after SEC acceptance. Do not select events using future price changes or treat as tradable timing.

Separately test price-only direction prediction with train-prevalence, standardised LogisticRegression(C=.1) and RandomForest(max_depth=5,min_samples_leaf=75) across annually walk-forward 2022-26, >=5-session purge, features available at close: lags 1/3/5, range, volume and QQQ lag. All candidates retained, even failures. Events preview surprise exploratory correlation across all three horizons with permutation n=10,000 and seed fixed. Not a causal/backtest claim.

Major known caveats: symbol universe selected retrospectively; correlated panel (11 equities incl QQQ); close-to-close labels untradable at signal close; no dividend/transaction costs; one 10-event sample with non-PIT estimates and potential multiple testing. Widen chronology and source conditions before any live deployment.
