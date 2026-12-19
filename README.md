# RIFT-135 / SUN Research

**Author** · [Javid Shamsi](https://github.com/javidsun)

Private research workspace for SUN, independent dataset experiments and reproducibility of QQQ forecasts at **1, 3 and 5 trading-day horizons**.

## Evidence status

- Stage40 SUN v0.1 was trained in an earlier environment; SUN is **SHADOW_ONLY**.
- SUN v0.1 pooled directional AUCs: **0.487584 / 0.459845 / 0.442413**. Directional advantage is **not demonstrated**.
- Risk-output results are exploratory. **Do not interpret risk-MAE improvement as trading alpha**.
- Canonical existing Master: `RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip` (ChatGPT Library). Selected source files are migrated under `legacy/`; raw data, checkpoints and complete historical artifacts remain outside Git.

## Repository purpose

Independent training, validation, reproducibility, research documentation and manifests. **Do not commit** raw SIP market data, licensed datasets, checkpoints, credentials, original Master ZIPs or large binary artifacts.

This branch contains the actual training source and synthetic engineering tests; market-data training was not rerun. See `docs/MIGRATION_RUNBOOK.md` and `manifests/MASTER_RELEASES.json` in the bootstrap pull request.


See `docs/SOURCE_MIGRATION.md`, `docs/qa/RESULTS.json` and `manifests/SOURCE_MIGRATION.json` for the current migration evidence.

## Copyright

Copyright © 2026 [Javid Shamsi](https://github.com/javidsun). All rights reserved.
