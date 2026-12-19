# Source migration

`RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip` (original archive, kept outside Git)

This checkout includes the Stage40 training source and synthetic tests. The migration did not rerun market-data training. See the [offline replay guide](STAGE40_OFFLINE_REPLAY.md) for the required inputs.

Selected source files were copied into [legacy](../legacy/) with their original bytes preserved. Raw SIP market data, licensed datasets, model checkpoints and complete historical results remain outside Git. Keep credentials, original archives and large binary artifacts out of commits.

## Check the migration

Run `python tools/validate_migration.py` from the repository root to check tracked files, Python syntax and the migrated source against the manifest. After installing the CI dependencies, run `python tools/verify_clean_room_git_restore.py` to test restoration from a clean Git clone.

- [Migration runbook](MIGRATION_RUNBOOK.md) and [original archive inventory](../manifests/MASTER_RELEASES.json)
- [Source migration report](SOURCE_MIGRATION.md) and [file manifest](../manifests/SOURCE_MIGRATION.json)
- [Recorded QA results](qa/RESULTS.json) and [recovery instructions](PROJECT_RECOVERY.md)
- [Scientific status](SCIENTIFIC_STATUS.md) for the limits of the research evidence
