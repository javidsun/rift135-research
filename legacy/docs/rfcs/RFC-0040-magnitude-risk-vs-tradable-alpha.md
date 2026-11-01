# RFC-0040: Separate Predictive Risk, Policy Utility, and Executable Alpha
Status: Experiment executed, artifacts frozen in v0.40.

## Hypothesis
The Stage38/39 volatility-magnitude Ridge candidate can preserve part of its risk-budget tracking advantage relative to calibrated Vol20 when total portfolio gross exposure is equal every day.

## Non-negotiable constraints
- Exactly 1/3/5 sessions; 11 immutable symbol universe; 2022-24 development only, label maturity already controlled by parent.
- No 2025+ market ZIP read or decoded.
- Stage34 primary family 6 tests, date-clustered HAC10, BH/FDR, yearly sign and exposure error < 1e-9.
- Keep all source hash receipts and all 6 outcomes. No success-only filter.
- Split crossing label-only correction after initial test failure recorded as amendment.

## Outcome
Matched exposure +3.30/5.97/5.50% relative risk-MSE vs Vol20 on 1/3/5. Only 1/3 BH6 significant. No signed-return gross excess significance in any horizon; cash dividend and NBBO missing; no net trading alpha, paper/live execution blocked.

## Follow-up gates
PIT macro publication, licensed/frozen consensus, quote evidence, dividend total returns, true execution cost, and consented one-time locked holdout validation. Keep risk candidate at DEV_ONLY.
