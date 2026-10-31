# RIFT-135 Independent Research Master — v0.20

**Release date:** 2026-10-26  
**Previous canonical release:** v0.19 (all 249 previous files preserved byte-for-byte).  
**Scope:** Independently investigating event-driven returns for exactly **1 / 3 / 5 trading sessions**. **Not** the NASDAQ_AI_Master software repository.  
**New evidence:** 9 original annual ZIPs contributed by the user, Jan 2018–Sep 2026, copied unchanged into this master. No fabricated download or predictions.

## Actual full raw market-data ingestion

- 105 monthly SIP OHLCV datasets, 11 requested symbols, **15,899,465 raw minute bars**.
- SHA-256 checked for every original CSV against its Alpaca receipt and annual manifest; row counts checked; exact SIP feed, raw adjustment and 11 expected fields verified.
- Duplicate `(symbol, timestamp_utc)` = 0; invalid OHLC = 0; malformed timestamps/feed/month/symbol = 0.
- Observed 09:35 pairs: **24,153 / 24,178**. Missing **25** pairs. All 11 are missing 09:35 on 2020-03-09 and 2020-03-16; remaining 3 are isolated.
- Official XNYS session minutes observed: **9,364,068 / 9,393,780 = 99.684%**. Nonexistent minutes should not be imputed without evidence.
- Prior 2024-Jul/Aug/Sep versions have different byte hashes because their CSV row order differs; all 502,646 complete rows match exactly as multisets (literal line comparison). Original versions preserved.

### Annual coverage

| Year | Months | Raw bars | 09:35 pairs | Official-session minute coverage |
|---|---:|---:|---:|---:|
| 2018 | 12 | 1,554,383 | 2,761/2,761 | 99.804% |
| 2019 | 12 | 1,526,081 | 2,771/2,772 | 99.574% |
| 2020 | 12 | 1,706,946 | 2,761/2,783 | 99.602% |
| 2021 | 12 | 1,631,921 | 2,772/2,772 | 99.035% |
| 2022 | 12 | 1,829,360 | 2,760/2,761 | 99.656% |
| 2023 | 12 | 1,881,745 | 2,749/2,750 | 99.825% |
| 2024 | 12 | 1,945,641 | 2,772/2,772 | 99.835% |
| 2025 | 12 | 2,082,488 | 2,750/2,750 | 99.910% |
| 2026 | 9 | 1,740,900 | 2,057/2,057 | 100.000% |

### Where the data physically live **inside this Master ZIP**

`07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_2018.zip` through `..._2026.zip` are embedded as **byte-identical original annual archives**, not links or download scripts. Each nested ZIP contains actual monthly `.csv`, `.receipt.json`, and year-level manifest.

Extract annual files without downloading from Alpaca:

```bash
unzip RIFT135_Independent_Research_Master_v0.20_2026-10-26.zip '07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/*'
unzip 07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_2018.zip -d restored_2018
```

Audit manifests: `06_RESEARCH/23_STAGE13_COMPLETE_MULTYEAR_SIP_ARCHIVE/ANNUAL_AUDIT_MANIFEST.json`, `MONTHS_AUDIT.csv`, `AUDIT_SUMMARY.json`.

### Material research warnings — NOT backtest-ready

1. Prices are **raw/unadjusted**: splits (AAPL, NVDA, AVGO, TSLA etc.) and dividends must be treated explicitly; returns across splits calculated naively are wrong.
2. The API presents historical FB stock under META; verify historical symbol mapping and actual trade availability before using historical cross-sectional universe labels.
3. A bar with label 09:35 reflects trades within 09:35–09:36, **not** a guaranteed fill at exactly 09:35; evaluate first eligible next-period execution with quotes/slippage.
4. Entire source is only OHLCV, NOT point-in-time analyst forecasts, event announcement evidence, economic company graph, quotes or corporate-action adjustments.
5. Early close / volatility interruptions require calendar-aware scheduling. Last UTC calendar-date boundary can truncate some after-hours trades on final NY date.
6. These 11 continuously observed symbols, selected retrospectively, are not a survivorship-bias-free reconstruction of historical NASDAQ-100 constituents.
7. High sample correlation: 15.9m intraday rows are NOT 15.9m independent event labels. Formal out-of-sample return alpha remains **unproven**.
8. Raw SIP data rights and redistribution remain subject to the applicable market-data provider license. Store privately, do not republish indiscriminately.

**Study status:** DATA_RECEIVED_AND_AUDITED; **TRADING_BACKTEST_STATUS: NO_GO** pending corporate actions, point-in-time events/expectations, fill mechanics, temporal purging, and costs.
