# RIFT-135 — v0.36 ALFRED PIT admission rules

Supersedes the *ALFRED ingestion implementation notes* in v0.35; all earlier historical versions remain immutable.

1. `output_type=1` is required for the current row-based `date/value/realtime_start/realtime_end` parser. Types `2/3` require separate format-specific parsers; never treat them as type 1.
2. Every original JSON page, receipt, CSV, and original upload archive must be included with SHA256; URL query must redact credentials.
3. Compare raw JSON to CSV at every observation/realtime interval/value, including missing sentinels, using exact Decimal equality; quarantine partial pagination and inconsistent intervals.
4. ALFRED `realtime_start` is date-resolution known-at semantics; not an intraday BLS publication timestamp, same-day 09:35 ET availability, or a snapshot of expectations.
5. Do not use ALFRED values for market trading features until first-release event time/first-publication, BLS release calendar and revision handling are independently verified and tested against decision timestamp. When unknown, quarantine (conservative next-session delay is a *proposal*, not automatic approval).
6. Historical consensus must have pre-release immutable snapshot and source rights; revised actual != forecast, and latest dataset != historical first print.
7. All five series remain **UNKNOWN_QUARANTINED**, `for_model=False`. No model training, signal generation, or trade execution triggered here.
8. Preserve four previously approved parallel model families and horizons 1,3,5 trading days; enforce walk-forward, purge/embargo and execution-cost gates. Master is independent, append-only, and `AGENTS.md` remains authoritative.

**Research status:** NO-GO; no model admission and no trading alpha claimed.
