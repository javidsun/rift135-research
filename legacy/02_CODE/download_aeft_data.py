#!/usr/bin/env python3
"""Fetch public, raw financial-research sources with provenance. Python 3.10+; stdlib only.

No training labels, forward returns, or company relationships are inferred by this script.
The script is intentionally separate from any NASDAQ-AI canonical Master repository.
"""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, date, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib import error, request
from zoneinfo import ZoneInfo

FIRE_ROOT = "https://raw.githubusercontent.com/hmhamad/FIRE/main/fire/data"
FIRE_SPLITS = {"fire_train.json": 2117, "fire_dev.json": 454,
               "fire_test.json": 454, "fire_types.json": None}
SEC_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SEC_COMPANYFACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SEC_SUBMISSION_ARCHIVE = "https://data.sec.gov/submissions/{name}"
GDELT_EVENTS = "https://data.gdeltproject.org/events/{day}.export.CSV.zip"
KNOWN_CIKS = {
    "AAPL": 320193, "MSFT": 789019, "NVDA": 1045810, "AMZN": 1018724,
    "GOOGL": 1652044, "META": 1326801, "AMD": 2488, "AVGO": 1730168,
    "TSLA": 1318605,
}
FINANCIAL_TAGS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
    "SalesRevenueNet", "Assets", "NetIncomeLoss", "OperatingIncomeLoss",
    "NetCashProvidedByUsedInOperatingActivities",
)
DEFAULT_TICKERS = "AAPL,MSFT,NVDA,AMZN,GOOGL,META,AMD,AVGO"


def atomic_fetch(url: str, target: Path, user_agent: str, min_delay=0.25,
                 timeout=45, retries=3, dry_run=False) -> dict:
    """Download exact source bytes; no HTML scraping. Never silently overwrite."""
    if dry_run:
        return {"url": url, "target": str(target), "status": "planned"}
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.stat().st_size:
        return {"url": url, "target": str(target), "status": "existing",
                "bytes": target.stat().st_size, "sha256": hash_file(target)}
    req = request.Request(url, headers={"User-Agent": user_agent,
                                        "Accept": "application/json,text/csv,application/zip,*/*",
                                        "Accept-Encoding": "identity"})
    last_error = None
    for attempt in range(retries):
        tmp = target.with_name(target.name + ".part")
        try:
            time.sleep(min_delay)
            with request.urlopen(req, timeout=timeout) as response, tmp.open("wb") as f:
                content_type = response.headers.get("Content-Type", "")
                # Guard against anti-bot error documents with 200 OK.
                if "text/html" in content_type and not target.suffix.lower() in (".html", ".htm"):
                    raise ValueError(f"Unexpected HTML instead of dataset: {url}")
                while True:
                    b = response.read(1024 * 256)
                    if not b:
                        break
                    f.write(b)
            if tmp.stat().st_size == 0:
                raise ValueError(f"Empty response: {url}")
            tmp.replace(target)
            return {"url": url, "target": str(target), "status": "downloaded",
                    "bytes": target.stat().st_size, "sha256": hash_file(target),
                    "fetched_at_utc": datetime.now(timezone.utc).isoformat()}
        except (error.URLError, TimeoutError, OSError, ValueError) as exc:
            last_error = exc
            tmp.unlink(missing_ok=True)
            if attempt < retries - 1:
                time.sleep(1.5 * (2 ** attempt))
    return {"url": url, "target": str(target), "status": "failed",
            "error": str(last_error)}


def hash_file(path: Path) -> str:
    dig = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 256), b""):
            dig.update(block)
    return dig.hexdigest()


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for item in records:
            f.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")


def rows_of_columnar(data: dict) -> list[dict]:
    """SEC filing arrays are columnar; preserve aligned columns and missing fields."""
    cols = [k for k, v in data.items() if isinstance(v, list)]
    if not cols:
        return []
    counts = {len(data[c]) for c in cols}
    if len(counts) != 1:
        raise ValueError(f"Unequal lengths for filing columns: {counts}")
    return [dict(zip(cols, vals)) for vals in zip(*(data[c] for c in cols))]


def eastern_to_utc(value):
    """SEC acceptanceDateTime is an ET clock value; not guaranteed public availability."""
    if not value:
        return None
    try:
        d = datetime.fromisoformat(value)
        if d.tzinfo is None:
            d = d.replace(tzinfo=ZoneInfo("America/New_York"))
        return d.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


def filter_filing_rows(rows: list[dict], start: date, end: date,
                       ticker: str, cik: int) -> tuple[list[dict], list[dict]]:
    filings, events = [], []
    seen = set()
    for r in rows:
        filed = r.get("filingDate", "")
        accession = r.get("accessionNumber", "")
        if not filed or not (start.isoformat() <= filed <= end.isoformat()) or not accession:
            continue
        if accession in seen:
            continue
        seen.add(accession)
        form = r.get("form", "")
        if form not in ("8-K", "8-K/A", "10-K", "10-K/A", "10-Q", "10-Q/A"):
            continue
        doc = r.get("primaryDocument", "")
        # SEC archive URLs are evidence references, not downloaded filing contents.
        link = (f"https://www.sec.gov/Archives/edgar/data/{cik}/"
                f"{accession.replace('-', '')}/{doc}") if doc else None
        record = {
            "ticker": ticker, "cik": f"{cik:010d}", "form": form,
            "accession_number": accession, "filing_date": filed,
            "report_date": r.get("reportDate") or None,
            "sec_acceptance_ts_eastern": r.get("acceptanceDateTime") or None,
            "sec_acceptance_ts_utc": eastern_to_utc(r.get("acceptanceDateTime")),
            "first_publicly_available_at": None,  # MUST be independently determined!
            "items": r.get("items") or None,
            "primary_document_url": link,
            "source": "SEC EDGAR submissions",
        }
        filings.append(record)
        if form.startswith("8-K"):
            events.append({**record, "event_type_label": None,
                           "event_materiality": None, "surprise": None,
                           "relationship_type": None,
                           "status": "unclassified_candidate"})
    return filings, events


def extract_financial_facts(data: dict, ticker: str, start: date, end: date):
    facts = data.get("facts", {}).get("us-gaap", {})
    records = []
    for tag in FINANCIAL_TAGS:
        for unit, items in facts.get(tag, {}).get("units", {}).items():
            for v in items:
                filed = v.get("filed")
                if not filed or not (start.isoformat() <= filed <= end.isoformat()):
                    continue
                if v.get("form") not in ("10-K", "10-Q", "10-K/A", "10-Q/A", "8-K"):
                    continue
                # Preserve ALL vintage revisions: never take latest value as historical truth.
                records.append({
                    "ticker": ticker, "cik": f"{int(data.get('cik', KNOWN_CIKS[ticker])):010d}",
                    "tag": tag, "unit": unit, "value": v.get("val"),
                    "start": v.get("start"), "end": v.get("end"),
                    "filed": filed, "accession_number": v.get("accn"),
                    "form": v.get("form"), "fy": v.get("fy"), "fp": v.get("fp"),
                    "frame": v.get("frame"), "source": "SEC XBRL companyfacts",
                    "first_publicly_available_at": None,
                })
    records.sort(key=lambda o: (o["filed"], o["tag"], o["end"] or ""))
    return records


def download_fire(out: Path, agent: str, dry_run: bool):
    manifests = []
    for name, expected in FIRE_SPLITS.items():
        target = out / "raw" / "fire" / name
        report = atomic_fetch(f"{FIRE_ROOT}/{name}", target, agent, dry_run=dry_run)
        if report["status"] != "failed" and not dry_run:
            try:
                content = read_json(target)
                observed = len(content) if isinstance(content, list) else None
                report["record_count"] = observed
                if expected is not None and observed != expected:
                    report["warning"] = f"Expected {expected}, got {observed}"
            except (OSError, ValueError) as exc:
                report["status"] = "invalid_json"
                report["error"] = str(exc)
        manifests.append(report)
    return manifests


def download_sec(out: Path, agent: str, tickers: list[str], start: date,
                 end: date, dry_run: bool):
    reports = []
    for ticker in tickers:
        cik = KNOWN_CIKS[ticker]
        base = out / "raw" / "sec" / ticker
        submission_target = base / "submissions_current.json"
        rpt = atomic_fetch(SEC_SUBMISSIONS.format(cik=cik), submission_target, agent,
                           dry_run=dry_run)
        reports.append(rpt)
        if dry_run or rpt["status"] == "failed":
            continue
        root = read_json(submission_target)
        rows = rows_of_columnar(root.get("filings", {}).get("recent", {}))
        for historical_file in root.get("filings", {}).get("files", []):
            first, last = historical_file.get("filingFrom", ""), historical_file.get("filingTo", "")
            if first and last and (last < start.isoformat() or first > end.isoformat()):
                continue
            name = historical_file["name"]
            if not re.fullmatch(r"CIK\d{10}-submissions-\d{3,4}\.json", name):
                # SEC controls archive names, but do not trust arbitrary file paths.
                raise ValueError(f"Unexpected SEC archive name: {name}")
            old_target = base / name
            old_report = atomic_fetch(SEC_SUBMISSION_ARCHIVE.format(name=name), old_target, agent)
            reports.append(old_report)
            if old_report["status"] != "failed":
                archive = read_json(old_target)
                rows.extend(rows_of_columnar(archive))
        filings, candidates = filter_filing_rows(rows, start, end, ticker, cik)
        write_jsonl(out / "normalized" / "sec_filings" / f"{ticker}.jsonl", filings)
        write_jsonl(out / "normalized" / "sec_8k_candidates" / f"{ticker}.jsonl", candidates)
        reports.append({"ticker": ticker, "artifact": "sec_filings", "records": len(filings)})
        reports.append({"ticker": ticker, "artifact": "sec_8k_candidates", "records": len(candidates)})
        fact_target = base / "companyfacts.json"
        fact_report = atomic_fetch(SEC_COMPANYFACTS.format(cik=cik), fact_target, agent)
        reports.append(fact_report)
        if fact_report["status"] != "failed":
            records = extract_financial_facts(read_json(fact_target), ticker, start, end)
            write_jsonl(out / "normalized" / "sec_financial_facts" / f"{ticker}.jsonl", records)
            reports.append({"ticker": ticker, "artifact": "sec_financial_facts", "records": len(records)})
    return reports


def download_gdelt(out: Path, agent: str, day: date, dry_run: bool):
    # Raw GDELT event data is NOT a classified financial news/contract dataset.
    url = GDELT_EVENTS.format(day=day.strftime("%Y%m%d"))
    return [atomic_fetch(url, out / "raw" / "gdelt" / f"{day:%Y%m%d}.export.CSV.zip",
                         agent, dry_run=dry_run)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sources", default="fire,sec", help="fire,sec,gdelt")
    ap.add_argument("--sec-user-agent", default="", help="REQUIRED for SEC: 'Your Name email@domain.com'")
    ap.add_argument("--tickers", default=DEFAULT_TICKERS)
    ap.add_argument("--start", default="2018-01-01")
    ap.add_argument("--end", default="2024-12-31")
    ap.add_argument("--gdelt-date", default="2024-10-01")
    ap.add_argument("--out", type=Path, default=Path("aeft_research_data"))
    ap.add_argument("--dry-run", action="store_true", help="Print planned URLs; no network")
    args = ap.parse_args(argv)
    requested = {v.strip().lower() for v in args.sources.split(",") if v.strip()}
    if not requested or requested - {"fire", "sec", "gdelt"}:
        ap.error("--sources must contain fire, sec, gdelt")
    try:
        start, end, gdelt_day = date.fromisoformat(args.start), date.fromisoformat(args.end), date.fromisoformat(args.gdelt_date)
    except ValueError as exc:
        ap.error(str(exc))
    if start > end:
        ap.error("--start must be <= --end")
    tickers = [x.strip().upper() for x in args.tickers.split(",") if x.strip()]
    unknown = set(tickers) - set(KNOWN_CIKS)
    if unknown:
        ap.error(f"Unmapped SEC ticker(s): {sorted(unknown)}; add verified CIK mapping first")
    if "sec" in requested and not args.dry_run and (not args.sec_user_agent or "@" not in args.sec_user_agent):
        ap.error("SEC requires --sec-user-agent with your own real contact email")
    agent = args.sec_user_agent or "AEFT-Research-Downloader (contact configured for SEC only)"
    reports = []
    if "fire" in requested:
        reports.extend(download_fire(args.out, agent, args.dry_run))
    if "sec" in requested:
        reports.extend(download_sec(args.out, agent, tickers, start, end, args.dry_run))
    if "gdelt" in requested:
        reports.extend(download_gdelt(args.out, agent, gdelt_day, args.dry_run))
    if not args.dry_run:
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / "download_manifest.json").open("w", encoding="utf-8") as f:
            json.dump({"version": "0.1.0", "captured_at_utc": datetime.now(timezone.utc).isoformat(),
                       "date_filter": {"start": args.start, "end": args.end},
                       "sources_requested": sorted(requested), "records": reports}, f,
                      indent=2, ensure_ascii=False)
    for rpt in reports:
        print(json.dumps(rpt, ensure_ascii=False))
    if any(r.get("status") in ("failed", "invalid_json") for r in reports):
        print("One or more downloads failed; see manifest and retry.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
