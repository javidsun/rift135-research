> Historical bootstrap runbook. Source migration progress and exact limitations now appear in SOURCE_MIGRATION.md; older NOT_EXECUTED statements below describe the bootstrap state.

# Research Nazdaq AI — controlled migration runbook

## Purpose and status
This is a **GitHub scaffolding release only**, not a transfer of the original Master contents or a trained model. The two source ZIPs remain in ChatGPT Library, referenced by `manifests/MASTER_RELEASES.json`. **No raw SIP data, checkpoint or source archive has been pushed.**

## Acceptance gates
1. Obtain exact immutable original ZIPs from Library and preserve redundant backups.
2. Verify SHA-256 against `manifests/MASTER_RELEASES.json` before extraction.
3. Inventory **all members**, including nested ZIPs; preserve byte hashes, names, original relationships and origin paths. Refuse unsafe archive paths and ZIP bombs. Do not silently skip sealed historical holdouts; record them without decoding restricted content.
4. Scan for credentials and licensed/restricted content **before committing**. Treat scanned files as untrusted until reviewed.
5. Stage ordinary source, rules, RFCs, ADRs and tests in separate Git branches. Preserve exact legacy paths before refactoring.
6. Keep original Master ZIPs, raw licensed market data, binary model weights, and large artifacts **outside Git** in a permitted encrypted vault. Record content hashes and authorized storage references in private manifests.
7. Verify data-license conditions before moving licensed Alpaca SIP bytes to any third-party cloud provider (including GitHub, LFS, CI artifacts or object storage).
8. Test real import paths, dependency installation, suites, feature timing, trained checkpoint reloads, and 1/3/5 horizon contracts on a functioning runner. No green badges until executed.
9. Preserve SUN=SHADOW_ONLY, ensemble weight=0, live trading disabled. No raw 2025+ historical data can be claimed as an untouched holdout.
10. Publish release receipts and an independent QA report before promoting any Master version.

## Local verification (after downloading Masters)
```bash
shasum -a 256 'RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip'
shasum -a 256 'NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip'
```
Compare the entire 64-character digest exactly against the manifest. Do not publish data if any mismatch.

## Dataset tracking
The Stage40 report documents 60 monthly 2020–2024 Alpaca SIP files with 8,995,613 rows over the observed symbols; the wider historical total (about 15.9 million) must be independently re-inventoried. Row counts are not file counts or independent training samples.

Use DVC only after selecting storage explicitly authorized by data rights. A DVC pointer does not grant permission to copy source data to a new location.

## Decision log
- Decision: two private repos: `javidsun/nazdaqAi` (main system) and `javidsun/rift135-research` (independent research).
- Decision: immutable legacy archives stay in authorized offline storage; never force-push/destroy research history.
- Decision: use a bootstrap PR, then a second migration PR following raw archive verification.
- Open: the prior RIFT v0.47 artifact was not verified as published to Library; do not assume it is canonical.
- Open: license assessment, dataset inventory, CI execution, raw-to-derived lineage and validated source extraction.

## Next action
Download both exact Masters to a trusted machine, verify SHA-256, and run an independent **read-only, recursive archive inventory** with a file/size/hash manifest before staging any extracted source. Until this is done, Git contains only scaffold and source receipts.

