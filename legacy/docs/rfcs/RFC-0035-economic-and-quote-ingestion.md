# RFC-0035 — Point-in-time macro and historical quote acquisition
**Status:** PROPOSED / NOT EXECUTED AGAINST AUTHENTICATED EXTERNAL SERVICES. **Date:** 2026-10-26.

## Goal
Ingest CPI/NFP/UNRATE/FEDFUNDS date vintages, first-publication BLS releases, pre-publication CPI/NFP and EPS revenue consensus, and real historical SIP quotes. Store every source response and SHA256. Preserve all original archived Master members.

## Sequence
1. Obtain `FRED_API_KEY`, restore DNS for `api.stlouisfed.org`, fetch `output_type=3` revision events, page through counts. Verify value revisions and official release clock separately.
2. For CPI/NFP releases, supplement archived first-report PDFs/HTML and BLS schedule with verified actual release timestamps; provider must attest the consensus *snapshot time*.
3. Acquire Estimize authorized trial/API or academic/institutional dataset, or licensed LSEG PIT fields for earnings. Obtain legal review of backtest and redistribution terms, and quote actual usage limitations.
4. Obtain `APCA_API_KEY_ID`, `APCA_API_SECRET_KEY`, fetch QQQ and other 10 symbols quotes using SIP feed and pagination. Cross-check feed, NBBO spread, sizes and viable entry times.
5. Create normalized datasets with quarantined rows when PIT proof missing, then lock A0/A1 OOS protocol before training four model families.

## Failure modes
No credentials; DNS fail; API 401/403/429; truncated pagination; license forbids redistribution; forecast timestamp reconstructed; economic data back-revised; NBBO crossed quotes; missing venue availability; invalid bid/ask sizes; intraday release time ambiguous; overlapping label leakage.

## Acceptance gate
No `A1` feature until raw-source timestamp admissible. No financial gain claim absent statistically validated independent OOS Brier and net risk-adjusted return after realistic costs.
