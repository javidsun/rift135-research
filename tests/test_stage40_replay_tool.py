"""Synthetic archive/scorecard contracts for replay_stage40_offline; NO market data."""
from __future__ import annotations
import csv
import hashlib
import importlib.util
import zipfile
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "replay_stage40_offline.py"
spec = importlib.util.spec_from_file_location("replay_tool", SCRIPT)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

def make_fixture(tmp_path, monkeypatch, omit=None):
    stage = tmp_path / "legacy/02_CODE/STAGE40"
    stage.mkdir(parents=True)
    monkeypatch.setattr(tool, "STAGE40", stage)
    ck = b"synthetic-checkpoint-placeholder-not-real-weights"
    master = tmp_path / tool.MASTER_NAME
    sources = {f"02_CODE/STAGE40/{name}": ("fixture-" + name).encode()
               for name in tool.CODE_FILES}
    for name in tool.CODE_FILES:
        (stage / name).write_bytes(sources[f"02_CODE/STAGE40/{name}"])
    items = {**sources,
             tool.SUN_FINAL_CHECKPOINT: ck,
             "08_DERIVED/STAGE40/PRIMARY_METRICS.csv":
                 b"horizon,model,auc,brier,log_loss\n1,sun_raw,0.48,0.25,0.70\n"}
    for name in tool.ARTIFACTS:
        items.setdefault(name, b"synthetic_fixture")
    for y in range(2020, 2025):
        items[f"07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{y}.zip"] = b"fixture"
    if omit is not None:
        items.pop(omit)
    with zipfile.ZipFile(master, "w") as archive:
        for key, value in items.items():
            archive.writestr(key, value)
    return master, hashlib.sha256(master.read_bytes()).hexdigest(), hashlib.sha256(ck).hexdigest()

def test_preflight_accepts_only_matching_migrated_code_and_checkpoint(tmp_path, monkeypatch):
    master, sha, ck = make_fixture(tmp_path, monkeypatch)
    status = tool.preflight(master, expected_sha=sha, expected_ck=ck)
    assert status["status"] == "PREFLIGHT_PASS"
    assert status["historical_pit_verified"] is False
    assert status["sun_mode"] == "SHADOW_ONLY"
    assert status["sun_ensemble_weight"] == 0

def test_preflight_denies_altered_original_source(tmp_path, monkeypatch):
    master, sha, ck = make_fixture(tmp_path, monkeypatch)
    (tool.STAGE40 / tool.CODE_FILES[0]).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="differs from original Master"):
        tool.preflight(master, expected_sha=sha, expected_ck=ck)

def test_preflight_denies_missing_annual_market_archive(tmp_path, monkeypatch):
    omit = "07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_2022.zip"
    master, sha, ck = make_fixture(tmp_path, monkeypatch, omit=omit)
    with pytest.raises(ValueError, match="Missing Master members"):
        tool.preflight(master, expected_sha=sha, expected_ck=ck)

def test_preflight_denies_outer_archive_sha_change(tmp_path, monkeypatch):
    master, sha, ck = make_fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="Master SHA256 mismatch"):
        tool.preflight(master, expected_sha="0" * 64, expected_ck=ck)

def test_metric_comparison_reports_numeric_delta(tmp_path):
    original = b"horizon,model,auc,brier,log_loss\n1,sun_raw,.48,.253,.703\n"
    path = tmp_path / "PRIMARY_METRICS.csv"
    path.write_bytes(original)
    assert tool.compare_metrics(original, path)["status"] == "PASS"
    path.write_text("horizon,model,auc,brier,log_loss\n1,sun_raw,.48,.260,.703\n")
    result = tool.compare_metrics(original, path)
    assert result["status"] == "FAIL"
    assert result["total_differences"] == 1
