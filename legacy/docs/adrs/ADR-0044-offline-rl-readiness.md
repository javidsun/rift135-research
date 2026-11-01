# ADR-0044 — Defer RL training until identifiable offline / forward evaluation
Status: Accepted as research safety gate; not an authorization to trade.
Date: 2026-10-29
Context: 2025+ sealed holdout was already consumed; SIP minute bars do not supply counterfactual fills or logging policy probabilities. RL can overfit simulation assumptions and costs.
Decision: Retain 4 parallel baseline classifiers and 1/3/5-day horizons; add offline-RL only as optional experimental overlay. Before training evaluate causal availability, trajectory support, measured costs and verified origination. Block policy value claims when no legitimate sequential OPE. Preserve original input Master in new additive ZIP version. No real-money deployment.
Alternatives: (A) immediate SAC/PPO training rejected for unjustified causal economics; (B) static/threshold sizing as required baseline; (C) future conservative offline CQL/IQL after evidence passes. Consequences: slower but auditable progress, avoids unsupported alpha claims.
