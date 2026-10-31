# RFC-0025: Reproducible daily split-only panel
**Implemented research prototype, 2026-10-26.**

Input: one canonical Master with unchanged 9 annual ZIPs, 105 CSV + SHA receipts. Parse all 15.9m actual minute bars, authoritative XNYS calendar, split issuer registry. Deduplicate session/symbol boundaries. Output daily session panel with observed first/last RTH, 09:35, coverage, EOD returns, lag 1/3/5, forward 1/3/5 split-only label; null invalid endpoints; explicit full CA NO-GO.

Control tests: source SHA and rows, RTH count exactly 9,364,068, 9 split event transitions, 21,868 eligible triple horizons, session half-days, absence of future split knowledge in lag features, forward label tail guard. Full source script and independent automated tests included.

Research next: obtain licensed corporate-action daily snapshots; validate dividends and ex-dates; exchange primary closing prices; compare split-adjusted bars against provider independent feed.
