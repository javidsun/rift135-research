# RIFT-135 / SUN Research

RIFT-135 tests whether a model can estimate both the direction and the size of QQQ price moves.

## What it is

The project evaluates forecasts **1, 3 and 5 trading sessions** ahead.
[SUN v0.1](legacy/02_CODE/STAGE40/sun_model.py) uses a shared NumPy encoder with separate outputs for the probability of an upward move and the expected absolute return.
[Training code](legacy/02_CODE/STAGE40/train.py) compares SUN with Logistic Regression, XGBoost, LightGBM and Random Forest.
SUN remains in shadow mode with **weight 0** in [NASDAQ AI](https://github.com/javidsun/nazdaqAi).

## Architecture

```mermaid
flowchart TD
    A["Market archives and session checks"] --> B["Prior-session features and labels"]
    B --> C["SUN and comparison models"]
    C --> D["Walk-forward evaluation"]
    D --> E["Research decision and reports"]
    R["Research rules"] --> G["Evidence gates"]
    G --> E
```

| Where to look | What you’ll find |
| --- | --- |
| [Research stages](legacy/02_CODE/) | Ingest tools and selected experiments from STAGE18_TO_20 through STAGE40 |
| [Stage40](legacy/02_CODE/STAGE40/) | Feature construction, SUN, training and report generation |
| [Rules](legacy/project/rules/) · [AUTO_QA](legacy/02_CODE/AUTO_QA/) | YAML protocols and research checks |
| [Tools](tools/) · [Tests](tests/) | Offline replay checks and synthetic examples |

## Engineering practices

- **Time boundaries.** The [data pipeline](legacy/02_CODE/STAGE40/data_pipeline.py) shifts features by one session and rejects labels spanning invalid sessions. The [training split](legacy/02_CODE/STAGE40/train.py) keeps training, calibration and evaluation windows separate.
- **Research rules.** The protocols define [point-in-time admission](legacy/project/rules/DATA_PIT_RESEARCH_GATES_v036.yaml), [holdout reuse limits](legacy/project/rules/RIFT135_HOLDOUT_CONSUMPTION_RULES_v041.yaml) and [calibration using prior years](legacy/project/rules/RIFT135_PREQUENTIAL_CALIBRATION_RULES_v045.yaml).
- **Review.** [Automated checks](legacy/02_CODE/AUTO_QA/strict_research_gate.py) inspect research evidence. The [Stage40 summary](legacy/02_CODE/STAGE40/summarize.py) records the research decision.

## Quality

**48 tests collected, 38 passed, 10 skipped.** The [source runner](tools/run_source_tests.py) passes 29 checks and skips 10 that need omitted research artifacts. The other 9 test [synthetic feature and label timing](tests/test_stage40_synthetic_contract.py) and [replay safeguards](tests/test_stage40_replay_tool.py).

[CI](.github/workflows/bootstrap-safety.yml) runs both suites, checks source integrity and [verifies a clean Git restore](tools/verify_clean_room_git_restore.py).

## Run offline checks

Use Python 3.12 and the [pinned CI dependencies](requirements-ci.txt). From the repository root, in a fresh virtual environment:

```bash
python -m pip install -r requirements-ci.txt
python tools/validate_migration.py
python -m pytest -q tests
python tools/run_source_tests.py
```

The [replay tool](tools/replay_stage40_offline.py) checks archive and checkpoint hashes before training. The synthetic tests exercise those checks without the original archive.

## Status and limitations

**Research project. No live trading. Results have not been independently validated.**

Raw market data is excluded because of licensing restrictions. Full Stage40 replay requires the original archive and checkpoint. See [scientific status](docs/SCIENTIFIC_STATUS.md).

## Documentation

[ADR directory](legacy/docs/adrs/) · [RFC directory](legacy/docs/rfcs/) · [QA report](docs/qa/RESULTS.json) · [Replay guide](docs/STAGE40_OFFLINE_REPLAY.md) · [Migration notes](docs/MIGRATION.md)

## Author and copyright

**Author** · [Javid Shamsi](https://github.com/javidsun)

Copyright © 2026 [Javid Shamsi](https://github.com/javidsun). All rights reserved.
