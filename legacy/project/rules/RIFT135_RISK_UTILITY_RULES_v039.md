# RIFT-135 Canonical Rules v0.39

**Project isolated:** RIFT-135. Single immutable versioned Master; no mixing with other research.

- Fixed horizons: 1, 3, 5 trading sessions. Do not unlock/read final 2025+ market holdout without explicit authorization and prior preregistration.
- Continue reporting all original failures and successes, including directional NO-GO in v0.37/v0.38 and research-grade risk forecast improvements in v0.38.
- Source: v0.38 hash-authenticated Stage32 derived predictions, development years 2022/23/24. Stage33 uses no new market data.
- Fixed Stage33 positioning rule: target = 0.015 * sqrt(h), sizing = clip(target/max(prediction,0.002),0.5,1.5).
- **No false promotions:** to promote risk budget sizing vs comparator require `q_BH6 < .05`, positive relative tracking improvement in every 2022/23/24 fold AND Ridge average exposure >= 98% of comparator. This stage obtains 0/6 promotions.
- Source of gains must be separated from capital exposure reductions. Report average exposure and downside threshold frequency by method and year.
- Compare development-year forecast MSE, then downstream risk-budget MSE with dynamic calibrated Vol20 and Range5 benchmarks. Do not infer net PnL from risk MSE.
- ALFRED remains PIT QUARANTINED until historical first-public availability is proved. Consensus and NBBO/real fill/dividend inputs unavailable and cannot be fabricated.
- Log preregistration SHA, SHA of prediction source, independent negative-control results and all tests. Keep 596 inherited v0.38 ZIP members byte-preserved.
- Split model forecasting performance, risk-policy utility, tradable alpha, and live readiness as four distinct status concepts.
- Paper or real trading remains NO-GO until economic execution, independent OOS and risk rules pass.
