# RESULTS: Treasury Yield Curve & Recession Signal Monitor

*Independent portfolio project built on public data (FRED), Jan 2024 – Dec 2026.*

All numbers below were computed by `python src/pipeline.py` from the raw FRED snapshot in `data/raw/`. Analysis window: **2024-01-02 to 2026-12-16** (739 trading days).

## Data cleaning log

- Frequency: **daily** (warm-up from `2023-09-01`)
- Rows loaded (incl. warm-up): **860**
- Holiday / all-missing rows dropped: **38**
- Partial rows after common end date dropped: **1**
- Single-series gap values forward-filled: **0**
- Missing values remaining after cleaning: **0**
- Observations in 2024-2026 analysis window: **739**

## Period summary (2024-01-02 to 2026-12-16)

| Series | Start (Pre-2024) | Latest | 2024-2026 Change | Min (Date) | Max (Date) | Unusual Moves | Latest Trend |
|---|---|---|---|---|---|---|---|
| 10Y-2Y Treasury Spread (`T10Y2Y`) | -0.35 pp | +0.19 pp | +0.54 pp | -0.47 pp (2024-05-24) | +0.74 pp (2026-01-30) | 49 | Downtrend |
| 10Y-3M Treasury Spread (`T10Y3M`) | -1.52 pp | +0.51 pp | +2.03 pp | -1.57 pp (2024-01-03) | +1.09 pp (2026-09-30) | 44 | Downtrend |
| 3-Month Treasury Yield (`DGS3MO`) | 5.40% | 4.39% | -1.01 pp | 3.62% (2025-12-18) | 5.52% (2024-06-03) | 58 | Uptrend |
| 2-Year Treasury Yield (`DGS2`) | 4.23% | 4.71% | +0.48 pp | 3.38% (2026-02-27) | 5.04% (2024-04-30) | 48 | Uptrend |
| 10-Year Treasury Yield (`DGS10`) | 3.88% | 4.90% | +1.02 pp | 3.63% (2024-09-16) | 5.31% (2026-10-05) | 44 | Downtrend |
| 30-Year Treasury Yield (`DGS30`) | 4.03% | 5.30% | +1.27 pp | 3.94% (2024-09-16) | 5.67% (2026-10-07) | 52 | Downtrend |

## Calendar-year breakdown (2024, 2025, 2026 YTD)

| Series | Year | Observations | Start | End | Year Change | Unusual Moves | Up Flags | Down Flags |
|---|---|---|---|---|---|---|---|---|
| 10Y-2Y Treasury Spread | 2024 | 250 | -0.35 pp | +0.33 pp | +0.68 pp | 20 | 17 | 3 |
| 10Y-2Y Treasury Spread | 2025 | 249 | +0.33 pp | +0.71 pp | +0.38 pp | 14 | 12 | 2 |
| 10Y-2Y Treasury Spread | 2026 | 240 | +0.71 pp | +0.19 pp | -0.52 pp | 15 | 7 | 8 |
| 10Y-3M Treasury Spread | 2024 | 250 | -1.52 pp | +0.21 pp | +1.73 pp | 20 | 14 | 6 |
| 10Y-3M Treasury Spread | 2025 | 249 | +0.21 pp | +0.51 pp | +0.30 pp | 9 | 5 | 4 |
| 10Y-3M Treasury Spread | 2026 | 240 | +0.51 pp | +0.51 pp | +0.00 pp | 15 | 7 | 8 |
| 3-Month Treasury Yield | 2024 | 250 | 5.40% | 4.37% | -1.03 pp | 21 | 8 | 13 |
| 3-Month Treasury Yield | 2025 | 249 | 4.37% | 3.67% | -0.70 pp | 16 | 8 | 8 |
| 3-Month Treasury Yield | 2026 | 240 | 3.67% | 4.39% | +0.72 pp | 21 | 15 | 6 |
| 2-Year Treasury Yield | 2024 | 250 | 4.23% | 4.25% | +0.02 pp | 16 | 11 | 5 |
| 2-Year Treasury Yield | 2025 | 249 | 4.25% | 3.47% | -0.78 pp | 13 | 5 | 8 |
| 2-Year Treasury Yield | 2026 | 240 | 3.47% | 4.71% | +1.24 pp | 19 | 14 | 5 |
| 10-Year Treasury Yield | 2024 | 250 | 3.88% | 4.58% | +0.70 pp | 19 | 13 | 6 |
| 10-Year Treasury Yield | 2025 | 249 | 4.58% | 4.18% | -0.40 pp | 10 | 4 | 6 |
| 10-Year Treasury Yield | 2026 | 240 | 4.18% | 4.90% | +0.72 pp | 15 | 8 | 7 |
| 30-Year Treasury Yield | 2024 | 250 | 4.03% | 4.78% | +0.75 pp | 19 | 15 | 4 |
| 30-Year Treasury Yield | 2025 | 249 | 4.78% | 4.84% | +0.06 pp | 18 | 7 | 11 |
| 30-Year Treasury Yield | 2026 | 240 | 4.84% | 5.30% | +0.46 pp | 15 | 8 | 7 |

## Regime analysis (10Y-2Y Spread terciles)

Tercile cut points computed from `T10Y2Y` over the analysis window: Low <= **0.19**, Medium, High > **0.49**.

| Series | Regime | Observations | Avg Level | Avg Change | Avg |Change| | Unusual Moves | Share Flagged |
|---|---|---|---|---|---|---|---|
| 10Y-2Y Treasury Spread | Low | 247 | -0.17 pp | +0.00 pp | +0.03 pp | 18 | 7.3% |
| 10Y-2Y Treasury Spread | Medium | 248 | +0.36 pp | -0.00 pp | +0.03 pp | 15 | 6.0% |
| 10Y-2Y Treasury Spread | High | 244 | +0.57 pp | +0.00 pp | +0.02 pp | 16 | 6.6% |
| 10Y-3M Treasury Spread | Low | 247 | -0.96 pp | +0.01 pp | +0.05 pp | 19 | 7.7% |
| 10Y-3M Treasury Spread | Medium | 248 | +0.45 pp | -0.00 pp | +0.04 pp | 14 | 5.7% |
| 10Y-3M Treasury Spread | High | 244 | +0.28 pp | +0.00 pp | +0.03 pp | 11 | 4.5% |
| 3-Month Treasury Yield | Low | 247 | 5.19% | -0.00 pp | +0.01 pp | 19 | 7.7% |
| 3-Month Treasury Yield | Medium | 248 | 4.15% | +0.00 pp | +0.01 pp | 23 | 9.3% |
| 3-Month Treasury Yield | High | 244 | 3.96% | -0.00 pp | +0.01 pp | 16 | 6.6% |
| 2-Year Treasury Yield | Low | 247 | 4.40% | +0.00 pp | +0.05 pp | 16 | 6.5% |
| 2-Year Treasury Yield | Medium | 248 | 4.25% | +0.00 pp | +0.04 pp | 18 | 7.3% |
| 2-Year Treasury Yield | High | 244 | 3.67% | -0.00 pp | +0.03 pp | 14 | 5.7% |
| 10-Year Treasury Yield | Low | 247 | 4.22% | +0.00 pp | +0.04 pp | 19 | 7.7% |
| 10-Year Treasury Yield | Medium | 248 | 4.61% | +0.00 pp | +0.04 pp | 14 | 5.7% |
| 10-Year Treasury Yield | High | 244 | 4.24% | +0.00 pp | +0.03 pp | 11 | 4.5% |
| 30-Year Treasury Yield | Low | 247 | 4.43% | +0.00 pp | +0.04 pp | 19 | 7.7% |
| 30-Year Treasury Yield | Medium | 248 | 5.00% | +0.00 pp | +0.04 pp | 15 | 6.0% |
| 30-Year Treasury Yield | High | 244 | 4.83% | +0.00 pp | +0.03 pp | 18 | 7.4% |
