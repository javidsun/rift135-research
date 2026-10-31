# AGENTS.md — Research safety and workflow

- Always preserve original Masters and historical results byte-for-byte.
- Selected legacy source is now migrated; see manifests/SOURCE_MIGRATION.json. This is not a complete Master reconstruction or a reproduced market-data training run.
- No committed licensed raw SIP data, financial market quotes, credentials, raw Master ZIPs or model checkpoint binaries.
- Do not decode sealed 2025+ historical holdout as novel evaluation. Previously inspected historical data is not prospective evidence.
- QQQ forecasts use 1/3/5 trading sessions. Original families remain Logistic Regression, XGBoost, LightGBM, Random Forest.
- SUN is a separate fifth candidate; **SHADOW_ONLY** with ensemble weight **0** until formal scientific gate approval. Never enable live trading.
- Maintain train/calibration/test chronology and point-in-time availability. Record actual data capture and release timestamps.
- Every claimed improvement must include executable code, data provenance, exact cohort, baselines, uncertainty estimates and negative controls.
- Work through reviewed PRs. Never rebase or overwrite historical experiment evidence.

