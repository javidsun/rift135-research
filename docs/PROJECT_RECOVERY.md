# PROJECT_RECOVERY — NASDAQ AI and RIFT-135
**Snapshot:** 2026-10-31 | **Purpose:** preserve research assets; NOT a live trading deployment.

## 1. Source code in private GitHub
Repositories: `javidsun/nazdaqAi` and `javidsun/rift135-research` (verified PRIVATE).

For **each** repository:
- Bootstrap draft PR #1: `chore/research-migration-bootstrap` -> `main` (still UNMERGED).
- Source draft PR #2: `chore/source-migration-20261031` -> bootstrap branch (still UNMERGED).
- The PR #2 *head* already includes bootstrap commits; the default `main` does NOT yet have the research source.

Canonical source-only snapshots (as last verified before this document):
| Repository | Prior imported legacy files | PR #2 migration commit | Notes |
| --- | ---: | --- | --- |
| NASDAQ | 182 (79 .py) | `3dfb67fa0e1930b35bf2e1bf373e99722a81c5f6` | Further recovery-tool commits exist |
| RIFT | 148 (69 .py) | `bfe6fe0bf0c315150da1c8517186e9e99fa27d66` | Further offline-test/replay commits exist |

Git branch names and immutable commit SHAs, **not links to chat messages**, are the primary remote source references. Do not delete these branches while the bootstrap and source PRs remain unmerged.

### Recover source from GitHub
```bash
git clone git@github.com:javidsun/nazdaqAi.git
cd nazdaqAi
git fetch origin chore/source-migration-20261031
git switch --detach origin/chore/source-migration-20261031
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ci.txt
python tools/validate_migration.py
python tools/run_source_tests.py
```
For RIFT, clone `git@github.com:javidsun/rift135-research.git` and use the corresponding migration branch. CI runs Python 3.12 on Linux; a macOS Python 3.13 environment may need dependency compatibility checks. Use separate working folders for each clone.

**Important:** Smoke tests confirm only the cases actually executed. Source-only test runners skip cases requiring missing external files. CI passing is not a complete end-to-end scientific reproduction.

## 2. Original canonical archive identities
The following checksums are *declared in signed-off migration manifests*, not newly independently calculated during this preservation pass:

| Archive | Expected bytes | Expected SHA-256 |
| --- | ---: | --- |
| `NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip` | 251054440 | `fc14e40d4e473c113a20a19531cc8f9df6d6e88599885f893a643f04b92d08a7` |
| `RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip` | 451566720 | `0d380991e864078db73662c8bb4a379f37bf01bdc977e733d75a2e80ee441b10` |

Library references:
- `/NASDAQ_AI_Master/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip`
- `/RIFT135/Archive_2026-10-25/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip`

Both Library source files were successfully **materialized as raw bytes in an ephemeral working container** on 2026-10-31. This proves retrievability in that operation, **not** verified SHA-256, durable off-platform backup, local disk availability or content-level extraction.

Check in a trusted private execution environment, without committing the ZIPs to Git:
```bash
shasum -a 256 "/secure/path/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip"
shasum -a 256 "/secure/path/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip"
unzip -t "/secure/path/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip"
unzip -t "/secure/path/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip"
```
Any SHA mismatch is a **FAIL** and must be investigated. ZIP archive presence or filename matching alone is not proof of integrity.

## 3. Data, model, and licensed/restricted artifacts — intentionally OUT of Git
- RIFT Master historical annual SIP ZIPs: `07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{2020..2024}.zip`. Verify data rights before replication to third-party storage.
- SUN final historical checkpoint: `08_DERIVED/STAGE40/checkpoints/SUN_v0.1_final_2024.npz`, declared SHA-256 `bcd501e9a6734b2c63ac4b064b8af9222fe9a09071272d18e2b6ee4be30f9750` (not independently rehashed in this pass).
- Stage40 outputs: `QQQ_DAILY.csv`, `FEATURE_LABEL_PANEL.csv`, `RAW_RECEIPTS.csv`, `ALL_PREDICTIONS.csv`, `CALIBRATORS.csv`, `MODEL_REGISTRY.json` and related reports.
- Secrets, .env files, original `.git` histories, source Masters, annual raw datasets, trained weights and private credentials must not be committed to either Git repo.

### Independent backups: still REQUIRED
Create at least one encrypted second backup in an **independent failure domain** (e.g., encrypted external disk separate from the Mac, or an explicitly authorized secure storage provider). A copy in the same ChatGPT Library/account or a different temporary folder is NOT an independent backup. Encrypt before storage, restrict access, check licensing, and keep the decryption/recovery method separate from the encrypted backup.
Verify both copies by exact SHA-256 comparison, archive open test and selective test extraction of non-sensitive files. Record backup date, medium, source hash and verification result; never commit private storage locations, access tokens or passwords.

## 4. Missing source and acceptance gates
- NASDAQ currently misses 12 canonical `legacy/configs/*` plus `legacy/pyproject.toml`; 7 source tests are skipped. Follow [NASDAQ config recovery issue](https://github.com/javidsun/nazdaqAi/issues/3) and `tools/restore_verified_configs.py`.
- RIFT Stage40 was historically trained but its full replay on original data has not run in these migration PRs. Follow [RIFT offline replay issue](https://github.com/javidsun/rift135-research/issues/3) and `tools/replay_stage40_offline.py`.
- `2025+` research observations are not a fresh untouched holdout.
- SUN remains **SHADOW_ONLY**, **ensemble weight 0**, **live orders prohibited**. Its historical direction AUC at 1/3/5 sessions remains 0.487584 / 0.459845 / 0.442413; no trading advantage demonstrated.

## 5. Preservation-only completion criteria
1. Confirm both repository visibility and remote source commit trees.
2. Restore missing original NASDAQ config bytes from SHA-verified Master, not fabricated values; rerun seven tests.
3. Confirm README/runbooks and data-free smoke tests on the intended final `main` commits after PR review. No automatic merge.
4. Independently verify original Master hashes and secure second backup; test restore.
5. Preserve redacted receipts and create a frozen archival tag/release only after review.
6. Mark research `PRESERVED / PAUSED` without retraining, backtesting or deploying.

**Status as of this document:** source safe on remote private PR branches; recovered canonical Masters available in Library; critical config and independent backup gates remain OPEN. This document is not a recovery test certificate.
