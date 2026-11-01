#!/usr/bin/env python3
"""Fail-closed, offline Stage40 replay against the verified canonical RIFT Master.

Never downloads data, pushes artifacts, executes orders, changes Git, or
promotes SUN. Explicit --execute is required for expensive market-data replay.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

MASTER_NAME = "RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip"
MASTER_SHA256 = "0d380991e864078db73662c8bb4a379f37bf01bdc977e733d75a2e80ee441b10"
SUN_FINAL_CHECKPOINT = "08_DERIVED/STAGE40/checkpoints/SUN_v0.1_final_2024.npz"
SUN_CHECKPOINT_SHA256 = "bcd501e9a6734b2c63ac4b064b8af9222fe9a09071272d18e2b6ee4be30f9750"
CODE_FILES = (
    "sun_model.py", "data_pipeline.py", "train.py", "summarize.py",
    "contracts.py", "test_stage40.py", "requirements-lock.txt",
)
STAGE40 = Path(__file__).resolve().parents[1] / "legacy" / "02_CODE" / "STAGE40"
ARTIFACTS = (
    "08_DERIVED/STAGE40/PRIMARY_METRICS.csv",
    "08_DERIVED/STAGE40/MODEL_REGISTRY.json",
    "08_DERIVED/STAGE40/RAW_RECEIPTS.csv",
    "08_DERIVED/STAGE40/FEATURE_LABEL_PANEL.csv",
    "08_DERIVED/STAGE40/QQQ_DAILY.csv",
    SUN_FINAL_CHECKPOINT,
)
KEYS = ("horizon", "model")
METRICS = ("auc", "brier", "log_loss")

def digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def digest_member(archive: zipfile.ZipFile, member: str) -> str:
    h = hashlib.sha256()
    with archive.open(member, "r") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def preflight(master: Path, expected_sha: str = MASTER_SHA256,
              expected_ck: str = SUN_CHECKPOINT_SHA256) -> dict:
    master = Path(master)
    if master.name != MASTER_NAME:
        raise ValueError("Unexpected Master ZIP name; use canonical v0.46")
    actual = digest_file(master)
    if actual != expected_sha:
        raise ValueError(f"Master SHA256 mismatch: {actual}")
    with zipfile.ZipFile(master) as archive:
        entries = set(archive.namelist())
        required = set(ARTIFACTS) | {f"02_CODE/STAGE40/{x}" for x in CODE_FILES}
        required |= {
            f"07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{y}.zip"
            for y in range(2020, 2025)
        }
        missing = sorted(required - entries)
        if missing:
            raise ValueError(f"Missing Master members: {missing}")
        checksum = digest_member(archive, SUN_FINAL_CHECKPOINT)
        if checksum != expected_ck:
            raise ValueError("Historical final SUN checkpoint mismatch")
        code_sha = {}
        for filename in CODE_FILES:
            member = f"02_CODE/STAGE40/{filename}"
            local = STAGE40 / filename
            if not local.is_file():
                raise ValueError(f"Missing migrated source: {local}")
            source_sha = digest_member(archive, member)
            local_sha = digest_file(local)
            if source_sha != local_sha:
                raise ValueError(f"Migrated Stage40 source differs from original Master: {filename}")
            code_sha[filename] = source_sha
        source_scores = list(csv.DictReader(
            archive.read("08_DERIVED/STAGE40/PRIMARY_METRICS.csv")
                   .decode("utf-8-sig").splitlines()
        ))
    return {
        "status": "PREFLIGHT_PASS",
        "master_sha256": actual,
        "final_checkpoint_sha256": checksum,
        "stage40_source_sha256": code_sha,
        "historical_primary_metrics_rows": len(source_scores),
        "reproduces_historical_training": False,
        "historical_pit_verified": False,
        "no_live_trading": True,
        "sun_mode": "SHADOW_ONLY",
        "sun_ensemble_weight": 0,
    }

def compare_metrics(reference_csv: bytes, generated: Path,
                    atol: float = 1e-6) -> dict:
    old = list(csv.DictReader(reference_csv.decode("utf-8-sig").splitlines()))
    with generated.open(newline="", encoding="utf-8-sig") as stream:
        new = list(csv.DictReader(stream))
    def idx(rows):
        result = {}
        for row in rows:
            key = tuple(row[k] for k in KEYS)
            if key in result:
                raise ValueError(f"Duplicate score key: {key}")
            result[key] = row
        return result
    expected, actual = idx(old), idx(new)
    if expected.keys() != actual.keys():
        return {"status": "FAIL", "reason": "Scorecard key mismatch",
                "missing": [list(x) for x in expected.keys() - actual.keys()],
                "extra": [list(x) for x in actual.keys() - expected.keys()]}
    differences = []
    for key in sorted(expected):
        for metric in METRICS:
            a, b = expected[key].get(metric), actual[key].get(metric)
            if a in (None, "") and b in (None, ""):
                continue
            try:
                ref, new_value = float(a), float(b)
            except (ValueError, TypeError):
                differences.append({"key": list(key), "metric": metric,
                                    "expected": a, "observed": b})
                continue
            if not (abs(ref - new_value) <= atol):
                differences.append({"key": list(key), "metric": metric,
                                    "expected": ref, "observed": new_value})
    return {"status": "PASS" if not differences else "FAIL",
            "compared_rows": len(expected), "tolerance_absolute": atol,
            "differences": differences[:100],
            "total_differences": len(differences)}

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--execute", action="store_true",
                        help="Explicitly authorize local replay of licensed data")
    opts = parser.parse_args()
    if not opts.master.is_file():
        parser.error("Original Master ZIP unavailable")
    report = preflight(opts.master)
    if not opts.execute:
        print(json.dumps(report, indent=2))
        print("Preflight only. Historical training NOT reproduced.")
        return
    output = opts.out.resolve()
    if output.exists():
        parser.error("Output destination must not already exist (no overwrite)")
    if output.is_relative_to(STAGE40.parents[2].resolve()):
        parser.error("Output must be outside the Git repository")
    output.mkdir(parents=True)
    report["status"] = "EXECUTION_STARTED"
    report["started_at_utc"] = datetime.now(timezone.utc).isoformat()
    report_path = output / "STAGE40_REPLAY_GATE.json"
    env = dict(os.environ)
    env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "PYTHONPATH": str(STAGE40)})
    commands = [
        [sys.executable, str(STAGE40 / "data_pipeline.py"),
         "--master", str(opts.master.resolve()), "--out", str(output)],
        [sys.executable, str(STAGE40 / "train.py"),
         "--panel", str(output / "FEATURE_LABEL_PANEL.csv"), "--out", str(output)],
        [sys.executable, str(STAGE40 / "summarize.py"), "--out", str(output)],
    ]
    report["executions"] = []
    try:
        for args in commands:
            with (output / ("REPLAY_STEP_" + str(len(report["executions"]) + 1) + ".log")).open("wb") as log:
                status = subprocess.run(args, cwd=STAGE40, env=env,
                                        stdout=log, stderr=subprocess.STDOUT, check=False)
            report["executions"].append({"command": args, "returncode": status.returncode})
            if status.returncode:
                raise RuntimeError(f"Replay command failed: {args[1]} (exit {status.returncode})")
        with zipfile.ZipFile(opts.master) as archive:
            orig = archive.read("08_DERIVED/STAGE40/PRIMARY_METRICS.csv")
        report["scorecard_comparison"] = compare_metrics(orig, output / "PRIMARY_METRICS.csv")
        generated_registry = json.loads((output / "MODEL_REGISTRY.json").read_text())
        if not all(x.get("mode") == "SHADOW_ONLY" and x.get("ensemble_weight") == 0
                   for x in generated_registry["records"]):
            raise RuntimeError("Unexpected SUN promotion flags in replay registry")
        report["new_checkpoint_sha256"] = digest_file(output / "checkpoints/SUN_v0.1_final_2024.npz")
        report["historical_checkpoint_byte_match"] = (
            report["new_checkpoint_sha256"] == SUN_CHECKPOINT_SHA256
        )
        report["status"] = ("REPLAY_NUMERIC_MATCH" if
                            report["scorecard_comparison"]["status"] == "PASS"
                            else "REPLAY_DIFFERENT_FROM_HISTORICAL")
    except Exception as err:
        report["status"] = "REPLAY_FAILED"
        report["failure"] = str(err)
        raise
    finally:
        report["ended_at_utc"] = datetime.now(timezone.utc).isoformat()
        report_path.write_text(json.dumps(report, indent=2) + "\n")
        print(f"Offline replay receipt: {report_path}")
        print(f"Status: {report['status']} — no data or checkpoints uploaded.")

if __name__ == "__main__":
    main()
