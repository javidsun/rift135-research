# RFC-0030 — Dual-track Technical + Fundamental protocol (RIFT-135)

**Status:** Proposed — research workflow; numerical Phase T performed, Phase F is evidence acquisition.

## Decision timestamp and universe
At the end of each official US trading session T, calculate only facts received at or before decision_time(T). Eligibility requires historical existence and the quality of **current/past** bars; never require T+h label availability for prediction. Historical ticker aliases and changing universe are not fully corrected in current dataset.

## Mathematical signals
- M_t^{(n)}=C_t/C_{t-n}-1, n in {1,3,5,10,20,60}, rolling vol and RSI/MACD/Bollinger/BREAKOUT/volume surprises.
- For observed price-volume proxy shock q_t=clip(r_t/(vol20_t+1e-4),-3,3)*(1+max(clip(zvol_t,-0.9,3),0)), define:
  H_exp,t = [sum_{d=0}^4 exp(-0.8d) q_{t-d}] / [sum exp(-0.8d)]
  H_del,t = [sum_{d=0}^4 (d/2)exp(1-d/2) q_{t-d}]/[sum (d/2)exp(1-d/2)]
  H_mix,t=(H_exp,t-H_del,t)/2; H_flat,t=mean(q_t,...,q_{t-4}).
  These are *market shock* signals, NOT real news sentiment.
- Actual AEF news event: q_j=C_j*N_j*R_j*S_j, H^N_{T,h}=sum_{j: available_j<=T, T-L<event_j} pi_{j,c} q_j K(T-u_j). Guard source types, UTC cutoff, original event duplication, scale normalization.
- Contracts/assets and graph: H^C=Σ public contract impacts K_C; H^A=Σ public Δassets K_A; G_T=Σ w_known*B_known*H^C. These are not instantiated without sourced PIT input.
- Fusion once qualified: logit(P(up))=b + θ_M M+θ_N H^N+θ_C H^C+θ_A H^A+θ_G G+γ(M×H^N)+..., with regularization and nonidentifiability checks.

## Empirical ablations completed on historical SIP
PREVALENCE, PRICE_L2, TECHNICAL_L2, MATH_KERNEL_L2, TECH_REGIME_L2. Train years < test-year with >=5 session embargo. Test years 2022–Sep2026 exploratory only. Report Brier, log-loss, matched-date HAC comparisons, selection top2 vs QQQ with missing outcome counts. Eight interpretable pattern families at 1/3/5 (24 combinations) and Benjamini–Hochberg correction. Costs and true fills NOT applied to closing-price selection.

## Fundamental data contract (mandatory)
For each event: event_id; company_id; event_category; document_hash; issuer_original_url; sec_acceptance_utc; FIRST_public_at_utc+evidence; asof_consensus_vintage_timestamp+value+source; measured_economic_magnitude; sign_definition; exposure_edge_id; edge_effective_interval; source_quality; decision_utc; accepted_mask. Unknown required input -> excluded from evidence-qualified fusion, retain row in ledger.

## Acceptance for scientific claims
Positive incremental paired OOS calibrated probability + matched cross-sectional advantage + robust year regime sensitivity + costs on real quote/bid-ask + prospective untouched holdout. Never treat current 2022–26 results as prospective. Do not calculate a 'fusion uplift' when no event passes source timestamp/vintage gate.

## Reproducibility
Script `02_CODE/STAGE24/stage24_parallel_research.py`, companion `pattern_event_study.py`; 12 pytest regressions; compare `08_DERIVED/STAGE24` outputs, hash original input, audit source register, preserve all previous ZIP members with same SHA-256.
