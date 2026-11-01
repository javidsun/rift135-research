# ADR: Byte-preserved source migration, separate repositories

Status: Accepted for this migration branch, pending PR review.

Migrate the 148 selected `rift135-research/legacy/` members without algorithm changes or renames. Preserve the export layout, content SHA-256 and reconstructed Master origin paths in SOURCE_MIGRATION.json. NASDAQ `legacy/` corresponds to the historical `project/` directory; RIFT `legacy/` corresponds to its research root. Do not merge Masters or histories.

Both bootstrap PRs #1 were open and draft when inspected. Branch from `chore/research-migration-bootstrap` and target it in a separate draft migration PR. After approved bootstrap merge, retarget the migration PR to main and recheck CI; do not merge automatically or rewrite history. The two repositories have no Git merge dependency on each other. NASDAQ SUN inference requires an explicitly provided RIFT module directory and separately verified checkpoint.

Preserve missing configuration and evidence as explicit blockers. Use PYTHONPATH to retain legacy import conventions. Do not invent packaging metadata or move algorithms during migration. Historical inventory reports remain intact and describe their original point in time.
