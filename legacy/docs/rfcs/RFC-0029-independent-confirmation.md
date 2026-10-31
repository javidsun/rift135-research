# RFC-0029: Independent RIFT-135 confirmation experiment
**Status:** Proposed / external data gates blocked.
**Research question:** Does frozen RF 1-day top-2 choice improve risk-adjusted net return over identical-date QQQ and momentum across untouched future sessions?
**Frozen candidates:** 1/3/5 horizons evaluated, RF-1D highlighted as **exploratory candidate**, not production; baseline TRAIN_PREVALENCE, LOGISTIC_L2 and momentum documented as comparators. Avoid retrospective threshold tuning.
**Required before claiming a result:** real historical/forward bid/ask quotes at reachable decision/execution times; dividends+splits+spinoffs, timestamped first news publication with primary source archived bytes/hash, point-in-time consensus vintage, ticker master; independent forward interval beyond exposed data.
**Outcomes:** Strategy per-date stock rank; benchmark-matched differences; market-factor-adjusted alpha; drawdown and turnover, all net of realistic spread, fees and fills. Missing prices and unmatched quotes recorded as unknown with explicit bounds, not omitted.
**Stopping rule:** If protected future interval does not show benefit after predeclared uncertainty/multiplicity and 2 cost assumptions, do not promote. A positive result from current 2022-2026 is only a hypothesis generator.
**Security and legal:** Keep API tokens in private key store; never include in release. Respect Alpaca historical SIP redistribution rights.
