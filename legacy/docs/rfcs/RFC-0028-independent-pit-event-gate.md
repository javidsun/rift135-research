# RFC-0028 — Minimal non-optional data contract for next discriminating test

Status: PROPOSED (not implemented)

**Only next investment in data**: a truly independent point-in-time economic event corpus, with fields `event_id`, `issuer_valid_at`, `event_type`, `first_public_utc`, `first_public_source`, `retrieved_at_utc`, `raw_event_sha256`, `raw_event_archive_path`, `consensus_release_vintage_at_decision`, `company_relationship_valid_from`, `relationship_source_hash`, `market_session_cutoff`, and `data_license`.

Acceptance before signal modeling: independent source evidence for time, original bytes retained, no backfilled future analyst consensus, price and quote timestamp aligned, corporate actions supported, no event feature originating after forecast cutoff. Quarantine events failing any mandatory field.

Minimum experiment must state frozen time span and one specified hypothesis in advance; compare economic-signal incremental skill against existing price-only and simple baselines with 1/3/5 days, purge/embargo, real quote-based friction; with data unavailable, NO_GO. Do not invent expected surprise from realized reported EPS. Keep previously exposed 2022–2026 separate from future independent holdout.
