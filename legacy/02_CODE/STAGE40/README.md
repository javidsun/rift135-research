# SUN Market-Only v0.1 reproduction
This release contains already-trained real weights and actual outputs. Commands below are for optional audit, not work delegated to the user.

Python 3.12.14 on CPU, seed 40, OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1. Exact dependency versions are in requirements-lock.txt and ENVIRONMENT.json. No GPU/PyTorch dependency: analytical NumPy gradients are checked against finite differences for every learned parameter.

From the extracted RIFT root, with dependencies installed:
```
export PYTHONPATH="$PWD/02_CODE/STAGE40"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python 02_CODE/STAGE40/data_pipeline.py --master /absolute/path/RIFT_MASTER.zip --out /absolute/path/reproduction
python 02_CODE/STAGE40/train.py --panel /absolute/path/reproduction/FEATURE_LABEL_PANEL.csv --out /absolute/path/reproduction
python 02_CODE/STAGE40/summarize.py --out /absolute/path/reproduction
python -m pytest -q 02_CODE/STAGE40/test_stage40.py
python 02_CODE/STAGE40/sun_model.py --checkpoint 08_DERIVED/STAGE40/checkpoints/SUN_v0.1_final_2024.npz --input 08_DERIVED/STAGE40/INFERENCE_EXAMPLE_INPUT.json
```
The tests inspect shipped artifacts under 08_DERIVED/STAGE40. To audit a fresh run, compare generated hashes with the registry and reproducibility receipt; tests never overwrite old artifacts. The data pipeline reads only five named annual archives 2020–24, checks all 60 original monthly receipts, and builds QQQ sessions against the exchange calendar. Baseline four-family checkpoints are trusted local joblib; SUN NPZ load disables pickle.

Scores describe a rolling training algorithm across three yearly validation folds, not the final checkpoint's independently verified performance. Final model uses 1,067 training rows ending June 2024 and 124 separate calibration rows from July–December 2024; it is not a 2026 current-market model. The final calibration map is stored, not automatically applied/promoted. Default interface returns raw probabilities.

Target: gross price movement, not net total return. 09:35 open is a bar proxy, not a real fill. h=1 exits the origin session, h=3 exits origin+2 sessions, h=5 exits origin+4. Features are strictly prior-session. Absolute-risk outputs estimate |same return| using a separate head and squared loss, not an independent directional probability.

All forecasts are retrospective reconstruction, SHADOW_ONLY, zero ensemble weight and execution_eligible=false. Historical arrival/revision vintages, current quotes, transaction costs, dividends, forward evidence, trained text/graph/RL remain absent.
