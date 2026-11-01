# RIFT-135 v0.35 Research Data Gates

1. **Raw integrity:** capture original bytes; `source_url`, retrieved timestamp, SHA256; no copying text snippets as binary datasets.
2. **Point-in-time:** `period`, `release_timestamp`, `available_at`, `as_of`, `vintage/revision`, timezone and calendar. Unknown timestamp -> quarantine or conservative following exchange session.
3. **Expectations:** must prove forecast snapshot `known_at < published_at`; `actual` only after official release. Reject reconstructed post-release consensus as prior belief.
4. **Label causality:** 1, 3, 5 full trading-session horizons; purged/embargo windows; last `h` days unlabeled.
5. **Execution:** historical SIP NBBO quote at feasible fill time and bid/ask/size; spread + slippage + fees + dividend/corporate actions; availability is not a fill.
6. **Models:** preserve Logistic, XGBoost, LightGBM, RF parallel; locked forward journal; recalibrate only on out-of-training matured labels; no repeated final holdout use.
7. **Versioning:** retain ALL original bytes, archive CRC, per-member SHA equivalence, incremental immutable docs/ADRs/RFCs; no silent merge into NASDAQ_AI Master.
8. **Claim gates:** software tests != alpha; external availability != downloaded; purchased API entitlement != snapshot validity; broad sample size != independent outcomes.
