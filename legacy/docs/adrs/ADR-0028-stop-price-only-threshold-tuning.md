# ADR-0028 — Stop posthoc price-only threshold search; demand incremental selection evidence

Status: ACCEPTED (research workflow decision, NOT approval to trade)

Context: Stage21 found positive average trade returns with after-close OOS scores in exposed years, but these were not measured against an equal-timestamp cross-sectional equity basket. Threshold variation changed signs.

Decision: Stage22 requires an ex-ante frozen top-two score ranking, contemporaneous same-date ten-name EW and lagged-momentum controls, explicit data-quality gates (never choose names by future outcome availability), and HAC confidence intervals. Zero independent validation is available; stop promotion of price-only improvements on these same years. Next gate is independent point-in-time event and quote evidence before any new economic-model alpha claim.

Trade-offs: The ten-name strict complete-case filter sacrifices most early-year dates. Results are conditional and lack a fully financed portfolio accounting model. The test directly answers incremental equity selection more clearly than trade mean alone, but cannot rule out a timing strategy or prove alpha is absent forever.

References: `06_RESEARCH/30_STAGE22_INCREMENTAL_SELECTION/REPORT_FA.md`, `08_DERIVED/STAGE22/CROSS_SECTION_SCORECARD.csv`.
