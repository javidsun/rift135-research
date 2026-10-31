# RIFT-135 — Rules v0.41

- Canonical source: v0.41 Master (additive child of v0.40); retain all 656 old ZIP members exactly.
- ONLY 1, 3 and 5 trading-session horizons.
- Keep all original raw minute data, original test receipts, earlier hypotheses, QA failures and both 2025+ pre/post early-close fix results.
- **Holdout 2025-01 through 2026-09 is CONSUMED.** Never tune, optimize, retrain on it, then call it independent OOS.
- Research-primary risk utility: 1- and 3-session equal-daily-notional Ridge versus training-calibrated Vol20, BH2, both held-out calendar periods positive. 5-session secondary only; no posthoc promotion.
- PIT gating: ALFRED requires verified public first-available timestamps. Any event graph/consensus without verified PIT remains research-only.
- Tradability gating: true NBBO/quote/fill, corporate actions, total return including dividends, market-access/transaction costs and a valid causal execution timeline required.
- **NO-GO for real trading and no proven net directional alpha**, irrespective of risk-budget score improvement.
- All future model selection must use NEW forward data; retain exact contradictory evidence and no selective reporting.
- Any error discovered before/after outcome visibility must be timestamped; method amendments after result must not be presented as preregistration.
