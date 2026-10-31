#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${RIFT135_QA_OUT:-${ROOT}/QA_REPORT}"
python "${ROOT}/02_CODE/AUTO_QA/strict_research_gate.py" --root "${ROOT}" --out "${OUT}" "$@"
