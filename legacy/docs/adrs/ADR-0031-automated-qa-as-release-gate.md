# ADR-0031 — Mandatory automated quality and evidence gates

Status: Accepted for reproducibility workflow; market alpha remains unverified.
Date: 2026-10-26

## Decision

Each future Master release shall execute one-command pytest discovery plus all available source SHA and derived-data checks. The release receipt must record PASS/FAIL/BLOCKED distinctly. A new release version alone must not count as market progress.

## Rationale

Old Stage18/22 tests have fragile hardcoded paths; checksum tests modify historical pycache unless Python bytecode writes are disabled. A single release runner resolves execution-layer dependencies temporarily without overwriting historical research data. Missing provider quotes, PIT consensus and truly fresh holdout cannot be reclassified as passing software tests.

## Alternatives

- Manually run selected stage tests: rejected, hard to reproduce.
- Ignore legacy tests: rejected, preserve audit of their actual result and fixture requirements.
- Treat runtime test PASS as trading GO: rejected, evidence-category error.
- Rerun blind optimizing thresholds on reused data: rejected, selection bias risk.
