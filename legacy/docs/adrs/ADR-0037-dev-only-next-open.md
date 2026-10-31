# ADR-0037 — Next-session RTH bar-open proxy and locked 2025+ holdout
Status: Accepted as development research proxy, NOT a validated fill. Date: 2026-10-27.

Decision: Signals use end-of-day t data and hypothetical next-session 09:30 NY bar-open entry, exiting close(t+h), for h=1/3/5. This removes the impossible same-close fill assumption, but a 1-minute OHLC open still is not executable NBBO. Data through 2024 only; chronological folds with label-end embargo; corporate splits through 2024; dividends absent. Historical 2025+ is untouched by feature extraction and scoring. Costs 5/10/25bps per side are stress scenarios only. No live trading authorization.
