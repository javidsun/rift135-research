# Executed source migration: rift135-research

The attached source-only archive contains 148 files for this repository (69 Python files). All are preserved byte-for-byte under legacy/. Zero attachment members for this repository were excluded. The archive-global receipt is copied separately as provenance metadata. The original two Master ZIPs were not changed or uploaded.

Source-only SHA-256: `385a1612a0a6e519459f64b5d3f9b2b482cf1c920af5e3fb6ddcf97720264802`. This is not either canonical Master hash. The full 331-member inventory records file types, sizes, hashes and classifications. Original ZIP CRC, safe paths, case-fold duplicates, symbolic links, nested archive signatures and UTF-8 checks passed. Credential patterns and candidate credential references were inspected; no credential-bearing files were identified. Environment variable names and mocked dummy credentials are code, not actual secrets. Regex review is not a guarantee that every possible secret format is detectable.

No raw SIP rows, market archives, checkpoint binaries or embedded .git directories are in the attached selection. Historical research scores and limitations in documentation are retained. Source redistribution licensing beyond the owner's private-repository instruction has not been established; no public license is invented. Market-data licensing remains unverified for redistribution and data is deliberately kept out of Git and LFS.

## Layout and imports

NASDAQ: legacy/src/nasdaq_ai, legacy/tests, legacy/scripts, legacy/docs, legacy/rules, legacy/sun_stage40. Run from legacy/ for historical relative CLI paths, with src on PYTHONPATH. One architecture test uses a bare architecture_contract import; the implementation is architecture_contract_v19.py. The runner creates a process-local import alias without changing legacy bytes.

RIFT: legacy/02_CODE contains historical stages and Stage40. Stage40 uses sibling imports and requires that directory on PYTHONPATH. Its tests expect derived artifacts under legacy/08_DERIVED/STAGE40; pipeline/training CLIs accept explicit data/output paths. Run release-building scripts only in a separately restored full workspace; their historical absolute paths are not production configuration.

## Scope and limitations

The source-only filter omitted NASDAQ configs/ and schemas/, packaging metadata and historical reports. In particular feature_catalog.yml, f3_baselines.yml, g3_1_protocol.yml and reward_protocol_four_models_v1.yml are not supplied. Data and checkpoint restoration requirements are listed in manifests/RESTORATION_REQUIREMENTS.json. Some historical source modules from the complete Masters may also be absent; completeness against full Masters was not verified.

Original algorithms and negative results are unchanged. SUN remains SHADOW_ONLY with ensemble weight 0 and execution_eligible false; live trading remains NO_GO. Its recorded directional AUCs are 0.487584 / 0.459845 / 0.442413 for 1/3/5 sessions, not newly measured here. Risk-head gains do not establish profitability, historical PIT is incomplete, and 2025+ is previously examined. Financial SLM and RL are not trained by this migration.

## Reproduce engineering validation

Use `python -m venv .venv`, install `requirements-ci.txt`, then `python tools/validate_migration.py` and `python tools/run_source_tests.py`. These are the same checks used by the source CI. Exact local commands, results and original failed collection output are preserved in docs/qa/. Market-data training and historical checkpoint reproduction are BLOCKED, not PASS.

The new draft PR depends on bootstrap PR #1 in this repository. No PR is merged automatically. See the migration ADR for branch handling and the CI RFC for the next engineering milestone.
