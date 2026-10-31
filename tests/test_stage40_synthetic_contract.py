"""Synthetic-only Stage40 data-contract checks.

No real bars, historical labels or checkpoints. These tests must NEVER be
reported as a market-data reproduction or proof of predictive alpha.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

STAGE40 = Path(__file__).resolve().parents[1] / "legacy" / "02_CODE" / "STAGE40"
sys.path.insert(0, str(STAGE40))
from data_pipeline import FEATURES, HORIZONS, features, make_panel


def synthetic_daily(n=90):
    sessions = pd.bdate_range("2024-01-02", periods=n)
    idx = sessions.strftime("%Y-%m-%d")
    t = np.arange(n, dtype=float)
    close = 100 + t * .11 + np.sin(t / 3) * .85
    frame = pd.DataFrame(index=idx)
    frame["open"] = close - .17
    frame["high"] = close + .35
    frame["low"] = close - .52
    frame["close"] = close
    frame["volume"] = 100000 + t * 310 + (t % 7) * 210
    frame["entry0935"] = close - .10
    frame["valid_session"] = True
    frame["decision_at"] = pd.to_datetime(
        [f"{day} 09:35:00" for day in idx]
    ).tz_localize("America/New_York")
    frame["close_at"] = pd.to_datetime(
        [f"{day} 16:00:00" for day in idx]
    ).tz_localize("America/New_York")
    return frame


def test_synthetic_prior_session_features_only():
    daily = synthetic_daily()
    original = features(daily)
    mutated = daily.copy()
    pivot = daily.index[60]
    mutated.loc[pivot:, ["open", "high", "low", "close", "volume"]] *= 3
    changed = features(mutated)
    pd.testing.assert_frame_equal(
        original.loc[:pivot, FEATURES],
        changed.loc[:pivot, FEATURES],
    )
    assert original.loc[pivot, FEATURES].notna().all()


def test_synthetic_horizons_labels_and_maturity():
    daily = synthetic_daily()
    panel = make_panel(daily)
    assert len(panel) >= 35
    assert not panel[FEATURES].isna().any().any()
    assert set(panel.columns).issuperset(
        {f"y_{h}" for h in HORIZONS}
    )
    for row in panel.itertuples(index=False):
        at = daily.index.get_loc(row.date)
        for h in HORIZONS:
            endpoint = at + h - 1
            assert endpoint < len(daily)
            expected = daily.iloc[endpoint]["close"] / daily.iloc[at]["entry0935"] - 1
            assert np.isclose(getattr(row, f"return_{h}"), expected, rtol=0, atol=1e-12)
            assert getattr(row, f"exit_date_{h}") == daily.index[endpoint]
            assert getattr(row, f"y_{h}") == float(expected > 0)
        assert pd.Timestamp(row.feature_cutoff_at) < pd.Timestamp(row.decision_at)


def test_synthetic_invalid_future_session_rejects_crossing_labels():
    daily = synthetic_daily()
    invalid = daily.index[60]
    daily.loc[invalid, "valid_session"] = False
    daily.loc[invalid, ["open", "high", "low", "close", "entry0935", "volume"]] = np.nan
    panel = make_panel(daily)
    dates = set(panel.date)
    for i in range(60 - max(HORIZONS) + 1, 61):
        assert daily.index[i] not in dates


def test_synthetic_future_labels_do_not_mutate_prior_features():
    daily = synthetic_daily()
    original = make_panel(daily)
    modified = daily.copy()
    start = daily.index[70]
    modified.loc[start:, "close"] += 40
    modified.loc[start:, "high"] += 41
    modified.loc[start:, "low"] += 39
    changed = make_panel(modified)
    cutoff = daily.index[69]
    a = original[original.date <= cutoff].set_index("date")
    b = changed[changed.date <= cutoff].set_index("date")
    common = a.index.intersection(b.index)
    assert len(common) > 10
    pd.testing.assert_frame_equal(a.loc[common, FEATURES], b.loc[common, FEATURES])
