# Project scientific gates

| Gate | Current evidence status |
|---|---|
| Original four baselines (Logistic, XGBoost, LightGBM, Random Forest) | Source migrated; complete configuration, datasets and trained artifacts not restored |
| SUN v0.1 trained checkpoint | Exists in RIFT v0.46 Master; NOT YET MIGRATED to Git |
| Directional forecasting edge | NOT DEMONSTRATED |
| SUN position in ensemble | SHADOW_ONLY, weight 0 |
| Risk magnitude head | Exploratory MAE improvements, no independent promotion |
| Historical PIT availability | BLOCKED |
| Fresh prospective holdout | BLOCKED |
| Executable price/quote/fill evidence | BLOCKED |
| Financial SLM | NOT TRAINED |
| RL | NOT TRAINED |
| Live trading | NO_GO |

**This document is a status declaration from Stage40 receipts, not a reproduction of tests in this GitHub repository.**


Migration engineering tests are recorded separately in docs/qa/RESULTS.json. Historical 2025+ observations were previously examined and are not a fresh holdout.
