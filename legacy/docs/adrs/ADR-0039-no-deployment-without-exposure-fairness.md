# ADR-0039 — Separate risk forecast quality from risk-budget deployment
Status: Accepted for research-only; production promotion rejected.

**Context:** v0.38 Ridge magnitude forecasts improve MSE, but directional alpha and economic execution are not validated.

**Decision:** Evaluate clipped risk exposure only as an additional, independent layer. Do not confuse smaller capital allocation with superior strategy. Require exposure parity (Ridge >=98% comparator), positive improvement in all three 2022/23/24 development years, BH 5% over six comparisons, and independent final holdout approval before any production permission.

**Alternatives rejected:** maximize Sharpe or optimize clipping bounds on 2022–2024; prematurely unlock 2025+, inject ALFRED revisions without intraday first-public-time; claim positive alpha from predicting |returns|.

**Consequence:** stage33 may report strong loss metrics without promotion. Preserve negative evidence, continue real SIP/NBBO quotes and PIT event reconstruction.
