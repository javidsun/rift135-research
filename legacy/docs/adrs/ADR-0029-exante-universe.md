# ADR-0029: Target availability must not govern inference universe
**Status:** Accepted for independent research validation, 2026-10-26.
**Context:** v0.26 OOS source `dropna(FEATS+[forward_label])` before both training and inference; Stage21/22 built economic choices from only those predictions. This is outcome-availability leakage in candidate universe.
**Decision:** Split train and inference universes. Require future labels only for training and retrospective scoring; at inference filter only features and quality available at signal time. Recompute exactly matching 109956 old probabilities and add 933 new unlabelled predictions; preserve original results as historical evidence.
**Consequences:** Earlier Stage21/22 positive PnL descriptions are no longer valid live-strategy evidence; retrospective pricing still censored and not a new holdout. Any future model must use the same ex-ante-universe protocol.
**Alternatives rejected:** Filling labels, assuming missing prices imply zero return, selecting a strategy by future completeness.
