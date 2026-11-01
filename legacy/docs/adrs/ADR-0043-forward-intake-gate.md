# ADR-0043 — Introduce a conservative forward intake gate
Status: Accepted for research tooling, not for live trading. 2026-10-29.

Context: v0.42 finds DEV-only risk ranking evidence but no independent tradable directional edge. Prior 2025+ holdout was consumed in v0.41.

Decision: Reject temporally invalid or incomplete JSONL evidence before aggregation. Keep models and 1/3/5-day horizons unchanged. Forbid promoting a passing schema gate to real-broker or trading approval.

Tradeoff: Requires explicit timestamps and evidence flags; false positives are possible because a Boolean verification flag does not prove vendor authenticity. External verification remains mandatory.
