# ADR-0020 — Preserve primary raw-year archives inside Master

- **Date:** 2026-10-26
- **Status:** ACCEPTED FOR ARCHIVING, NOT FOR TRADING

## Context
The user supplied nine annual market-data ZIPs representing 105 monthly Alpaca SIP OHLCV files; prior Master v0.19 only carried reported logs, not the raw multiyear data. All past Master entries must survive unchanged.

## Decision
Embed **all nine byte-identical annual ZIPs directly in the new canonical Master** under `07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/`. Keep the annual originals in the user's private ChatGPT Library as second retrieval path. Maintain SHA-256, row and temporal coverage manifests; preserve all 249 old files byte-for-byte. Do not rewrite data into a pseudo-adjusted normalized historical price series.

## Tradeoffs
- Master is hundreds of MB; this is intentional, enforcing full self-contained recovery.
- Nested ZIP extraction requires two steps, but keeps provider original bits and receipt evidence intact.
- Dedicated original yearly archives allow retrieval without downloading the entire Master.
- Not safe to publish raw market-data bundles publicly without reviewing the relevant license.

## Rejected
- Store just a metadata manifest and claim all records are in Master.
- Replace prior July/Aug/Sep rows solely because new raw CSV byte hashes differ (literal row multisets match).
- Ignore missing 09:35 bars as if continuous data were complete.
