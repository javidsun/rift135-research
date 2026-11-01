#!/usr/bin/env python3
"""Offline clean-room restore drill for the tracked Git source snapshot.

The drill clones the locally checked-out Git commit into a fresh temporary
directory, compares SHA-256 for *all* tracked files, then reruns the tracked
source-only integrity and unit test checks from that clone. No licensed data,
historical checkpoints, credentials, network requests or trading actions.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run(*args: str, cwd: Path, capture: bool = False) -> str:
    result = subprocess.run(
        list(args),
        cwd=cwd,
        check=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    return result.stdout.strip() if capture else ""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def drill(repo: Path, *, run_tests: bool = True) -> None:
    original = repo.resolve()
    if not (original / ".git").exists():
        raise ValueError("Source must be a Git checkout (not a ZIP extract)")
    head = run("git", "rev-parse", "HEAD", cwd=original, capture=True)
    files_text = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=original
    )
    files = [part.decode("utf-8") for part in files_text.split(b"\0") if part]
    if not files or not any(name.startswith("legacy/") for name in files):
        raise ValueError("Missing expected tracked legacy source files")
    with tempfile.TemporaryDirectory(prefix="nasdaq_git_restore_drill_") as temp:
        fresh = Path(temp) / "restored"
        # This is intentionally local; no GitHub credentials or network needed.
        run("git", "clone", "--no-local", "--quiet", "--no-checkout",
            str(original), str(fresh), cwd=original)
        run("git", "checkout", "--quiet", "--detach", head, cwd=fresh)
        actual_head = run("git", "rev-parse", "HEAD", cwd=fresh, capture=True)
        if actual_head != head:
            raise RuntimeError("Restored commit mismatch")
        restored_files = [
            chunk.decode("utf-8")
            for chunk in subprocess.check_output(
                ["git", "ls-files", "-z"], cwd=fresh
            ).split(b"\0") if chunk
        ]
        if sorted(files) != sorted(restored_files):
            raise RuntimeError("Restored tracked file paths differ")
        for rel in files:
            source = original / rel
            target = fresh / rel
            if source.is_symlink() or target.is_symlink():
                raise RuntimeError(f"Symlink not admitted: {rel}")
            if sha256_file(source) != sha256_file(target):
                raise RuntimeError(f"Restored file digest mismatch: {rel}")
        print(f"PASS: clean-room Git clone; commit={head}; tracked_files={len(files)}", flush=True)
        run(sys.executable, "tools/validate_migration.py", cwd=fresh)
        if run_tests:
            run(sys.executable, "tools/run_source_tests.py", cwd=fresh)
        print("PASS: clean-room source restoration and permitted verification", flush=True)
        print("LIMIT: data/checkpoints/Master ZIPs excluded; not a full scientific replay",
              flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--skip-tests", action="store_true")
    cli = parser.parse_args()
    drill(cli.repo, run_tests=not cli.skip_tests)
