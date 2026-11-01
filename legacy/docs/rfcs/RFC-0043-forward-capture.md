# RFC-0043 — Frozen forward capture and integrity contract
Status: Research implementation baseline, 2026-10-29.

Proposed capture: log canonical observation_id, prediction and decision timestamps, feature cutoff, latest market observation, quote time and NBBO bid/ask, source receipt, frozen model version, eventual realized return and observation time, split/dividend receipts, and independently verified execution cost/fill evidence. Timestamp comparisons use timezone-aware instants.

Acceptance: Stage37 schema gate passes; independently verify actual vendor signatures/receipt hashes; validate DST, calendars, corporate actions, feed latency and quote freshness policy; freeze models before forward evaluation; publish preregistered directional and calibration metrics as separate evidence gates. No retrospective cherry-picking.

Open: authenticated vendor data sourcing, fill reconciliation, cash-dividend completeness, independent forward sample size and economics. No live trading approval.
