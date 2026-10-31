# RFC-0039 — Downstream risk-budget utility before trading claims
Status: Experiment completed, candidate research-only, no promotion to live trading.

Question: Does a better magnitude forecast improve fixed risk-budget tracking when mapped to bounded exposure, compared with calibrated Vol20 and Range5?

Stage33 fixes the rule **before scoring**: `w=clip(0.015*sqrt(h)/max(abs_forecast, 0.002), 0.5, 1.5)` across h=1/3/5. Six primary comparisons with BH/FDR 5%, date-clustered HAC10, three-year positive gate, and exposure >= 98% of comparator. No optimizing or selecting this rule based on scored years.

Inputs are frozen Stage32 historical development predictions only. No broker quotes, dividends, ALFRED values, new market data, or 2025+ reads.

Tradeoffs: position capping avoids extreme leverage, but may underweight high-risk periods and apparently reduce tracked squared error by lowering capital exposure. Multiple overlapping positions and cross-asset correlation invalidate naive independent-row t tests; date-clustered HAC reduces but does not eliminate all dependence.

Verdict: retain downstream utility as secondary research evidence only. Full promotion blocked by exposure fairness/per-year consistency, despite some statistically positive loss comparisons.
