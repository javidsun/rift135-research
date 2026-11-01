# ADR-0030 — Technical and fundamental research run in parallel; evidence-gated fusion

**Status:** Accepted for RESEARCH architecture (not approval for live trading)
**2026-10-26 | RIFT-135 independent research, 1/3/5 trading sessions only**

## Context
Past work focused on price-only logistic/random-forest and did not fully evaluate AEF-T event kernels, technical patterns, mathematical regime nonlinearities. AEF-T synthetic numerical validity is not evidence of tradable real-world outcomes. The Stage23 ex-ante universe repair showed why outcome-dependent inference filters must be prohibited.

## Decision
1. **Technical lane:** compute causal close-time price/volume features, 1/3/5 direction, ranking and execution diagnostics. Test baselines, ablations, simple interpretable rules and mathematical shock-memory kernels without substituting these for actual news events.
2. **Fundamental lane:** collect original accepted SEC filings and issuer announcements, first-public timestamps, pre-event historical expectations/vintages, normalized magnitude of revenue/contracts/assets and point-in-time intercompany exposures. Every observation gets available_at <= decision_time and a proof/source receipt. An absent fundamental value is UNKNOWN, never zero.
3. **Fusion lane:** allow an event signal into an interaction/gating model only if both source-time and original-vintage tests pass. Compare technical-only, fundamental-only, and technical-plus-fundamental on **identical matured test folds** against historical prevalence and realistic cost benchmark. Keep future labels strictly outside inference universe.
4. Mathematical integral `int K dN` becomes a causal sum over *verified observed events*. Price/volume shock kernels are separate proxies, never mislabeled as news, contract, or fundamental signals.
5. All 2022–Sep2026 empirical findings remain **exploratory** due past exposure of that period. No model promotion without independent prospective data, quotes, dividends and net-cost evidence.

## Rejected alternatives
- Stopping all price/technical research because logistic/RF failed.
- Calling unknown fundamental fields 0 and fitting a combined model anyway.
- Optimizing more parameters and reporting nominal p<0.05 in previously explored data as confirmation.
- Interpreting numerical unit tests for the AEF kernel as positive stock-price predictability.

## Evidence
Stage24 runnable ablations, 12 passing tests, 24 transparent signal rules, event SEC acceptance gate, research report and source register.
