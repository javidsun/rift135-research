# RFC-0044 — Reproducible RL data contract and research benchmark
Status: Proposed, 2026-10-29
Goal: reproducible evaluation of a risk-aware decision overlay, without removing LR/XGBoost/LightGBM/RandomForest ensemble or 1/3/5 horizons.
Immutable fields: episode_id, step, decision_at, observation_cutoff, action, behavior_prob, reward_net, terminated, data_origin, split; real pipeline must extend with vendor/source receipt, policy hash, account/position state, bid/ask, corporate actions, liquidity and fees. Values logged at each decision must not depend on post-decision outcomes.
Acceptance: all tests pass, capture authenticated, split separation, action support, off-policy estimator justified, cost+turnover+drawdown included, forward locked evaluation. Synthetic fixtures prohibited as market evidence. Operational status NO-GO until independently evaluated.
Security: no keys in archives. Vendor files hashed, UTC source clock and ingest clock both recorded, data lineage immutable.
