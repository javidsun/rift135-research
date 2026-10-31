# ADR-0040: Exact Daily Exposure Matching for Risk Budget Evaluation
Status: Accepted for development-only research. No live-trading approval.

## Context
Stage33 showed apparent Ridge improvements partly confounded by lower average investment. Risk-MSE must be distinguished from execution profit and tail safety.

## Decision
For each session t, horizon h and comparator, use only already-published ex-ante model forecasts, transform Ridge exposure with a single positive multiplier and clamp to 0.5..1.5 until the **sum of all 11 positions** matches comparator total notional to 1e-9. Never read labels when constructing weights. Compare squared miss to target 1.5%*sqrt(h), HAC10 daily paired inference and BH across six fixed tests, positive yearly condition.

## Alternatives
- Force Ridge per-asset to comparator exact weights: destroys Ridge policy; rejected.
- Compare unadjusted Ridge and comparator weight allocations: capital confound; rejected.
- Match global mean exposure using full eval outcome period: ex-ante operating rule questionable; rejected.
- Refit/tune Ridge to achieve success: invalid posthoc, rejected.

## Consequences
Daily total exposure matches, but stock-level exposure, turnover, cash-dividend effects, tails and actual execution still differ. Development 1/3-day matched comparisons vs Vol20 pass fixed statistical gates, but final 2025+ holdout remains untouched and no true execution profits are established.

## Data incident and separate label-only fix
Raw unadjusted OHLC returns across five verified splits disagreed with preserved adjusted magnitudes in 30 unique predictions. Added explicit historical split factors for *outcome reconstruction only*, with source URLs, regression checks and documented after-error amendment. No model feature or original data overwritten.
