#!/usr/bin/env python3
"""Offline, SHA-locked staging of source/docs from canonical Master ZIPs.

Never pushes to GitHub. Does not extract raw SIP, embedded .git, model
checkpoints, archives, CSV/JSONL, reports or historical private data.
Requires Python 3.10+; standard library only.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath

MASTERS = {
    "nasdaq": ("NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip",
               "fc14e40d4e473c113a20a19531cc8f9df6d6e88599885f893a643f04b92d08a7"),
    "rift": ("RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip",
             "0d380991e864078db73662c8bb4a379f37bf01bdc977e733d75a2e80ee441b10"),
}
TEXT_EXT = {".py", ".md", ".rst", ".sh", ".command", ".yaml", ".yml",
            ".toml", ".ini", ".cfg", ".sql", ".ts", ".tsx", ".js"}
ALLOWED_NASDAQ = (
    "project/src/", "project/scripts/", "project/tests/",
    "project/docs/", "project/rules/", "project/sun_stage40/",
)
ALLOWED_RIFT = ("02_CODE/", "docs/adrs/", "docs/rfcs/", "project/rules/")
SOURCE_LIMIT = 2_000_000
DANGEROUS = re.compile(
    rb"-----BEGIN [^-]*PRIVATE KEY-----"
    rb"|gh[pousr]_[A-Za-z0-9_]{20,}"
    rb"|(?i:api[_-]?key|client[_-]?secret|password|access[_-]?token)"
    rb"\s*[:=]\s*['\"]?[A-Za-z0-9_./+=-]{20,}"
)

def digest_file(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def safe_name(name):
    if "\\" in name or "\x00" in name:
        return None
    p = PurePosixPath(name)
    if p.is_absolute() or not p.parts or any(part in ("..", ".") for part in p.parts):
        return None
    if any(":" in part for part in p.parts):
        return None
    return p

def is_symlink(info):
    return stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK

def get_source(project, member):
    if project == "nasdaq":
        prefix = "NASDAQ_AI_MASTER_v1.8.0/"
        if not member.startswith(prefix):
            return None
        local = member[len(prefix):]
        if not local.startswith(ALLOWED_NASDAQ):
            return None
        return local
    if not member.startswith(ALLOWED_RIFT):
        return None
    return member

def prepare(project, path, root, receipt):
    expected_name, expected_sha = MASTERS[project]
    if path.name != expected_name:
        raise ValueError(f"{project}: unexpected filename {path.name}")
    actual_sha = digest_file(path)
    if actual_sha != expected_sha:
        raise ValueError(f"{project}: source Master SHA mismatch: {actual_sha}")
    destination = root / ("nazdaqAi" if project == "nasdaq" else "rift135-research")
    records = []
    already = set()
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            chosen = get_source(project, info.filename)
            if chosen is None:
                continue
            rel = safe_name(chosen)
            if rel is None or is_symlink(info) or info.file_size > SOURCE_LIMIT:
                records.append({"path": info.filename, "status": "WITHHELD_UNSAFE_OR_LARGE"})
                continue
            if rel.suffix.lower() not in TEXT_EXT:
                continue
            if any(p in (".git", "__pycache__", ".pytest_cache", "node_modules")
                   for p in rel.parts):
                continue
            # Prevent filesystem collisions on macOS case-insensitive volumes.
            folded = str(rel).casefold()
            if folded in already:
                records.append({"path": info.filename, "status": "WITHHELD_DUPLICATE"})
                continue
            already.add(folded)
            try:
                # zipfile reads CRC-checked bytes; no arbitrary code is executed.
                data = archive.read(info)
                data.decode("utf-8")
            except (OSError, UnicodeError, RuntimeError, zipfile.BadZipFile):
                records.append({"path": info.filename, "status": "WITHHELD_UNREADABLE"})
                continue
            if DANGEROUS.search(data):
                records.append({"path": info.filename, "status": "WITHHELD_SECRET_PATTERN"})
                continue
            target = destination / "legacy" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(data)
            actual = hashlib.sha256(data).hexdigest()
            if digest_file(target) != actual:
                raise RuntimeError(f"staged hash mismatch: {info.filename}")
            records.append({
                "path": info.filename, "staged_path": str(target),
                "bytes": len(data), "sha256": actual, "status": "STAGED_FOR_REVIEW",
            })
    receipt[project] = {
        "master_sha256": actual_sha, "staged_files": sum(
            x["status"] == "STAGED_FOR_REVIEW" for x in records),
        "withheld_files": sum(
            x["status"] != "STAGED_FOR_REVIEW" for x in records),
        "records": records,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    backup = args.backup_dir.expanduser().resolve()
    output = args.out.expanduser().resolve()
    if output.exists():
        parser.error("Output already exists: use a NEW empty destination")
    if any((p / ".git").exists() for p in (output, *output.parents)):
        parser.error("Output cannot be within a Git repository")
    # Verify both archives before extracting any contents.
    for project, (name, sha) in MASTERS.items():
        candidate = backup / name
        if not candidate.is_file() or digest_file(candidate) != sha:
            parser.error(f"Master missing or invalid: {candidate}")
    output.mkdir(parents=True)
    receipt = {"status": "SOURCE_STAGED_NOT_COMMITTED_NOT_AUDITED",
               "warning": "Security and licensing review still required"}
    for project, (name, _) in MASTERS.items():
        prepare(project, backup / name, output, receipt)
    (output / "staging_receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for project in ("nasdaq", "rift"):
        print(f"{project}: {receipt[project]['staged_files']} staged, "
              f"{receipt[project]['withheld_files']} withheld")
    print(f"Staged files at {output}; nothing pushed to GitHub.")

if __name__ == "__main__":
    main()
