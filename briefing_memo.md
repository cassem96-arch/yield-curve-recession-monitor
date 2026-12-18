# Market Briefing Memo: Treasury Yield Curve & Recession Signal Monitor

**As of 2026-12-16**  |  Prepared by Elliot Cassem

*Independent portfolio project built on public data (FRED), Jan 2024 – Dec 2026.*

## Bottom line

As of **2026-12-16**, **10Y-2Y Treasury Spread (`T10Y2Y`)** stood at **+0.19 pp**, a move of **+0.54 pp** since the end of 2023. Its moving-average trend currently reads **Downtrend**, with **49** unusual-move alerts flagged across the 739-trading day window.

## Current dashboard snapshot

- **10Y-2Y Treasury Spread (`T10Y2Y`)**: latest **+0.19 pp** (+0.54 pp since end-2023), range -0.47 pp to +0.74 pp, currently in **Downtrend** (MA20: +0.21 pp, MA50: +0.30 pp).
- **10Y-3M Treasury Spread (`T10Y3M`)**: latest **+0.51 pp** (+2.03 pp since end-2023), range -1.57 pp to +1.09 pp, currently in **Downtrend** (MA20: +0.60 pp, MA50: +0.74 pp).
- **3-Month Treasury Yield (`DGS3MO`)**: latest **4.39%** (-1.01 pp since end-2023), range 3.62% to 5.52%, currently in **Uptrend** (MA20: 4.35%, MA50: 4.29%).
- **2-Year Treasury Yield (`DGS2`)**: latest **4.71%** (+0.48 pp since end-2023), range 3.38% to 5.04%, currently in **Uptrend** (MA20: 4.74%, MA50: 4.73%).
- **10-Year Treasury Yield (`DGS10`)**: latest **4.90%** (+1.02 pp since end-2023), range 3.63% to 5.31%, currently in **Downtrend** (MA20: 4.96%, MA50: 5.02%).
- **30-Year Treasury Yield (`DGS30`)**: latest **5.30%** (+1.27 pp since end-2023), range 3.94% to 5.67%, currently in **Downtrend** (MA20: 5.33%, MA50: 5.38%).

## Extremes and risk alerts

- **10Y-2Y Treasury Spread period low**: -0.47 pp on **2024-05-24**.
- **10Y-2Y Treasury Spread period high**: +0.74 pp on **2026-01-30**.
- **Regime thresholds (10Y-2Y Spread)**: Low <= **0.19**, High > **0.49**.

## What to watch

- Whether the 10Y-2Y and 10Y-3M spreads sustain positive territory or flatten back toward inversion.
- Whether 10-year and 30-year yields stay above their 50-day moving averages, signaling persistent term-premium pressure.

*Data: Federal Reserve Bank of St. Louis (FRED) series T10Y2Y, T10Y3M, DGS3MO, DGS2, DGS10, DGS30. Every figure is computed directly by `src/pipeline.py`; see `RESULTS.md`. Portfolio demonstration only; not investment advice.*
