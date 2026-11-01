# RIFT-135 v0.45 — Calibration admission rules

- A global scale learned on one volatility regime must not be assumed transferable to the next regime.
- Correcting mean bias alone is not sufficient calibration. Evaluate MAE, MSE, underprediction frequency and tail behavior on chronologically later data.
- Every calibrator must be fitted strictly on fully matured past labels, with a five-session year-end embargo in this experiment.
- Do not use 2025+ consumed holdout to select calibration parameters or claim independent improvement.
- Risk magnitude forecast and directional alpha are separate targets; even a calibrated risk model cannot authorize a trade.
- No production promotion: Stage39 is repeated-data DEV_ONLY, with 0/6 primary acceptance gates.
- Keep cost model, PIT, corporate actions and forward evidence gates blocked until verified independent evidence exists.
