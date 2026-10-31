# RFC-0042 — Forward risk calibration and independent validation

Status: Proposed, 2026-10-28. Scope: RIFT-135 only, horizons 1/3/5 sessions.

Build a shadow-only forward journal after 2026-09-30 with immutable timestamped predictions, forecasted absolute returns, top-risk rank, static-prior comparator, realized split/dividend total returns, quote-based execution costs and abstention policy. Store each decision before label maturity. Audit calibration by year and volatility regime, reliability plots, tail breach, exposure equality, turnover and net PnL separately. Register hypotheses, metrics and costs before scoring; no tuning on consumed 2025+ holdout.

Acceptance: stable calibration and risk-budget utility on genuinely new forward data; separately, positive net directional alpha after verified costs, multiplicity control and drawdown limits. Risk calibration PASS does not authorize trading without alpha and execution gates.

Blockers: quote entitlement, verified cash dividends, PIT macro/consensus and economic graph, independent new observations.
