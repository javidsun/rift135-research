# RFC-0038: DEV-only directional and risk forecast experimental tracks
Status: COMPLETED FOR DEV; EXECUTION/PIT GATES OPEN
Date: 2026-10-27

**Track D (directional)**: Four prespecified top-two ranking strategies across three horizons; equal-weight contemporaneous 10-stock benchmark; next session RTH open and t+h close proxy; Newey-West by date; BH across 12. Outcome 0/12.
**Track R (risk)**: Ridge(alpha=10), vol20, range5, ticker dummies; same-symbol historical mean benchmark, temporal expanding folds; pooled date HAC; BH across 9. Outcome 9/9 research-positive.
**Track R2 (strong baseline)**: train-only calibrated per-ticker vol20, range5, fixed EWMA(abs r1) span20; strong baseline primary vol20; BH across three. Outcome 3/3 research-positive.
**PIT**: ALFRED historical revision rows remain `UNKNOWN_QUARANTINED` and `for_model=False`. No macro feature added.
**Execution**: Bid/ask, dividend, explicit release time, consensus, OOS holdout, paper trading required; no key in this release.
**Repro**: Run scripts in `02_CODE/STAGE32` against immutable input v0.37. `02_CODE/STAGE32/test_stage32.py` checks stage sources, ancestor CRC and all result gates.
**Caveat**: Discovery positive for magnitude not directional alpha; no net positive return claimed.
