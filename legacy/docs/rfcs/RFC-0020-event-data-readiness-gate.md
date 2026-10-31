# RFC-0020 — Event-synchronous data readiness gate (proposal)

- **Status:** PROPOSED / NOT IMPLEMENTED
- **Scope:** RIFT-135 horizons: exactly 1, 3, 5 trading sessions

A release-safe event study requires company earnings/event time in ET with source receipt, point-in-time consensus/revenue/guidance (as observed before event), source-grounded company mapping, corporate-action-adjusted symbol price, an executable entry after knowledge time, market/QQQ baseline, transaction costs, and purged out-of-sample partitions.

The 2018–2026 market-data archive solves **only** historical raw-price source availability. Do not upgrade any model-validation or alpha claim based on added rows alone.

Next experiment (pending PIT event labels): pre-register 1/3/5 day event-window returns with open/close/new bars and verified execution lag; compare simple baselines vs proposed event-induced signals using strict time splits. Keep failures.
