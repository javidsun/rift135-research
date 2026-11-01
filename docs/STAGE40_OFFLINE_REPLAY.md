# Stage40 controlled offline replay — RIFT v0.46

**Status: Replay harness available; full canonical replay NOT RUN in this source-only migration.**

The original Stage40 v0.1 code and SHA-locked offline preflight are in:
- `legacy/02_CODE/STAGE40/{data_pipeline.py,train.py,summarize.py,sun_model.py}`
- `tools/replay_stage40_offline.py`

The runner refuses to proceed unless:
1. Canonical original RIFT Master v0.46 filename and full ZIP SHA-256 match.
2. Five annual SIP archives for 2020–2024, exact Stage40 derived evidence and checkpoint entries are present.
3. Final SUN v0.1 checkpoint member hash matches the original release receipt.
4. Seven migrated Stage40 code/contract/lock files match the canonical Master bytes.

## Run only in an authorized offline environment

Use a private environment with enough CPU, RAM and disk space, an accessible canonical Master ZIP, and permission to use the supplied market data. **Never commit the source ZIP, raw SIP rows, or checkpoints to GitHub.**

```bash
python tools/replay_stage40_offline.py \
  --master /private/path/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip \
  --out /private/reproduction/STAGE40_20261031
```

This default mode performs SHA-locked preflight only; it does not train a model. To explicitly authorize a replay, rerun with the `--execute` flag and an output path that does not already exist:

```bash
python tools/replay_stage40_offline.py \
  --master /private/path/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip \
  --out /private/reproduction/STAGE40_REPLAY_NEW \
  --execute
```

The runner executes the unchanged Stage40 data pipeline, training and summarization using the current Python environment. It compares the generated `PRIMARY_METRICS.csv` with the historical scorecard within an absolute tolerance of 1e-6 for AUC, Brier and log loss. Any mismatch is reported rather than hidden. The generated checkpoint is SHA-256 checked against historical weights; a numeric match does not itself guarantee byte-identical checkpoint output or historical PIT correctness.

Output remains local and untracked:
- `STAGE40_REPLAY_GATE.json` — machine-readable preflight/replay status.
- `REPLAY_STEP_1.log`, `REPLAY_STEP_2.log`, `REPLAY_STEP_3.log` — exact stage logs.
- Derived Stage40 datasets, scorecards and local-only checkpoints.

## Scientific status

The v0.1 SUN historical 1/3/5-session AUC scores were 0.487584 / 0.459845 / 0.442413. The model remains SHADOW_ONLY, ensemble weight 0, no live trading, NO_GO for alpha promotion. Replaying historical data is a reproducibility audit, not a new independent holdout or demonstration of trading edge. Historical data retrieval occurred later, so true point-in-time arrival data are not proven.

## Current acceptance gates

- [x] Migrated source identity relative to source-only export verified.
- [x] New synthetic temporal/horizon QA tests run in GitHub Actions.
- [x] Offline Master SHA/source/checkpoint preflight tool committed.
- [ ] Run preflight against canonical RIFT Master in authorized execution environment.
- [ ] Execute full 2020–2024 Stage40 replay and compare numerical outputs.
- [ ] Independently confirm any raw receipt differences / dataset licensing.
- [ ] Preserve a redacted receipt and QA decisions in a follow-up draft PR.
- [ ] Promote SUN only upon independent future evidence and separate governance review; **not part of this task**.
