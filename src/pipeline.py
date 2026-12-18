"""Treasury Yield Curve & Recession Signal Monitor — End-to-end data pipeline.

Independent portfolio project built on public data (FRED), Jan 2024 - Dec 2026.
Prepared by Elliot Cassem.

Run:  python src/pipeline.py
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "output"
PBI = OUT / "powerbi"
SQL_DIR = ROOT / "sql"
SQL_OUT = OUT / "sql_results"
CHARTS = ROOT / "charts"

CONFIG = {
    "repo": "yield-curve-recession-monitor",
    "title": "Treasury Yield Curve & Recession Signal Monitor",
    "short_desc": "U.S. Treasury yield curve (3M, 2Y, 10Y, 30Y) and 10Y-2Y / 10Y-3M recession spread monitor on 2024-2026 FRED data.",
    "topics": [
        "yield-curve",
        "treasury-rates",
        "macroeconomics",
        "fred-data",
        "duckdb",
        "power-bi"
    ],
    "freq": "daily",
    "primary_series": "T10Y2Y",
    "regime_series": "T10Y2Y",
    "regime_label": "10Y-2Y Spread",
    "chart_mode": "rates",
    "intro": "Tracks the U.S. Treasury term structure from 3-month bills to 30-year bonds alongside the 10Y-2Y and 10Y-3M recession-signal spreads, highlighting curve inversions, un-inversions, and unusual daily rate moves.",
    "watch_items": [
        "Whether the 10Y-2Y and 10Y-3M spreads sustain positive territory or flatten back toward inversion.",
        "Whether 10-year and 30-year yields stay above their 50-day moving averages, signaling persistent term-premium pressure."
    ],
    "series": [
        {
            "id": "T10Y2Y",
            "name": "10Y-2Y Treasury Spread",
            "unit": "pp",
            "kind": "diff",
            "freq_label": "Daily, percentage points"
        },
        {
            "id": "T10Y3M",
            "name": "10Y-3M Treasury Spread",
            "unit": "pp",
            "kind": "diff",
            "freq_label": "Daily, percentage points"
        },
        {
            "id": "DGS3MO",
            "name": "3-Month Treasury Yield",
            "unit": "%",
            "kind": "diff",
            "freq_label": "Daily, percent"
        },
        {
            "id": "DGS2",
            "name": "2-Year Treasury Yield",
            "unit": "%",
            "kind": "diff",
            "freq_label": "Daily, percent"
        },
        {
            "id": "DGS10",
            "name": "10-Year Treasury Yield",
            "unit": "%",
            "kind": "diff",
            "freq_label": "Daily, percent"
        },
        {
            "id": "DGS30",
            "name": "30-Year Treasury Yield",
            "unit": "%",
            "kind": "diff",
            "freq_label": "Daily, percent"
        }
    ]
}

FREQ = CONFIG["freq"]
SERIES_LIST = CONFIG["series"]
SERIES_IDS = [s["id"] for s in SERIES_LIST]
SERIES_META = {s["id"]: s for s in SERIES_LIST}
PRIMARY_ID = CONFIG["primary_series"]
REGIME_ID = CONFIG["regime_series"]

START = "2024-01-01"
if FREQ == "daily":
    WARMUP_START = "2023-09-01"
    MA_SHORT, MA_LONG, VOL_WINDOW = 20, 50, 20
    ANN_FACTOR = np.sqrt(252.0)
    FREQ_UNIT = "trading days"
elif FREQ == "weekly":
    WARMUP_START = "2023-06-01"
    MA_SHORT, MA_LONG, VOL_WINDOW = 4, 13, 13
    ANN_FACTOR = np.sqrt(52.0)
    FREQ_UNIT = "weeks"
else:
    WARMUP_START = "2023-01-01"
    MA_SHORT, MA_LONG, VOL_WINDOW = 3, 6, 6
    ANN_FACTOR = np.sqrt(12.0)
    FREQ_UNIT = "months"

FLAG_MULT = 2.0
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
PALETTE = ["#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#0891b2"]
BT = chr(96)
BT3 = BT * 3


def fetch_raw(raw_dir: Path = RAW) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for sid in SERIES_IDS:
        path = raw_dir / f"{sid}.csv"
        if not path.exists():
            urllib.request.urlretrieve(FRED_URL.format(sid), path)


def load_raw(raw_dir: Path = RAW) -> pd.DataFrame:
    frames = []
    for sid in SERIES_IDS:
        df = pd.read_csv(raw_dir / f"{sid}.csv")
        dc, vc = df.columns[0], df.columns[1]
        df[dc] = pd.to_datetime(df[dc])
        df[vc] = pd.to_numeric(df[vc], errors="coerce")
        s = df.set_index(dc)[vc].rename(sid)
        s = s[s.index >= WARMUP_START]
        if FREQ == "weekly":
            s = s.resample("W-FRI").mean()
        elif FREQ == "monthly":
            s = s.resample("MS").mean()
        frames.append(s)
    wide = pd.concat(frames, axis=1).sort_index()
    return wide


def clean(wide: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rows_loaded = int(len(wide))
    df = wide.copy()

    if FREQ == "daily":
        df = df[df.index.day_of_week < 5]

    all_missing_mask = df.isna().all(axis=1)
    holiday_dates = [d.strftime("%Y-%m-%d") for d in df.index[all_missing_mask]]
    df = df.loc[~all_missing_mask]

    last_valid_dates = {sid: df[sid].dropna().index.max() for sid in SERIES_IDS}
    common_end = min(last_valid_dates.values())
    partial_after_end = int((df.index > common_end).sum())
    df = df.loc[df.index <= common_end]

    ffill_counts = {}
    for sid in SERIES_IDS:
        before_na = int(df[sid].isna().sum())
        df[sid] = df[sid].ffill()
        after_na = int(df[sid].isna().sum())
        ffill_counts[sid] = before_na - after_na

    leading_na_rows = int(df.isna().any(axis=1).sum())
    df = df.dropna()

    in_window = df.loc[df.index >= START]
    log = {
        "frequency": FREQ,
        "warmup_start": WARMUP_START,
        "analysis_start": in_window.index.min().strftime("%Y-%m-%d"),
        "common_end_date": common_end.strftime("%Y-%m-%d"),
        "rows_loaded": rows_loaded,
        "holiday_rows_dropped": len(holiday_dates),
        "partial_rows_after_end_dropped": partial_after_end,
        "leading_na_rows_dropped": leading_na_rows,
        "ffill_counts": ffill_counts,
        "total_ffilled_cells": int(sum(ffill_counts.values())),
        "rows_kept_with_warmup": int(len(df)),
        "obs_in_window": int(len(in_window)),
        "missing_values_remaining": int(df.isna().sum().sum()),
    }
    return df, log


def compute_metrics(cleaned: pd.DataFrame) -> pd.DataFrame:
    records = []
    for sid in SERIES_IDS:
        meta = SERIES_META[sid]
        s = cleaned[sid]
        kind = meta["kind"]

        if kind == "pct":
            chg = s.pct_change()
        else:
            chg = s.diff()

        ma_short = s.rolling(MA_SHORT, min_periods=1).mean()
        ma_long = s.rolling(MA_LONG, min_periods=1).mean()
        roll_std = chg.rolling(VOL_WINDOW, min_periods=2).std()
        prev_std = roll_std.shift(1)
        unusual = ((prev_std > 0) & (chg.abs() > FLAG_MULT * prev_std)) | (
            (prev_std == 0) & (chg.abs() > 0)
        )

        mask = s.index >= START
        s_w = s.loc[mask]
        chg_w = chg.loc[mask]
        ma_s_w = ma_short.loc[mask]
        ma_l_w = ma_long.loc[mask]
        rstd_w = roll_std.loc[mask]
        unusual_w = unusual.loc[mask].fillna(False)

        if kind == "pct" and (s_w > 0).all():
            run_peak = s_w.cummax()
            drawdown = s_w / run_peak - 1.0
        else:
            run_peak = s_w.cummax()
            drawdown = s_w - run_peak

        trend = np.where(ma_s_w >= ma_l_w, "Uptrend", "Downtrend")
        direction = np.where(chg_w > 0, "Up", np.where(chg_w < 0, "Down", "Flat"))

        part = pd.DataFrame(
            {
                "date": s_w.index,
                "series_id": sid,
                "series_name": meta["name"],
                "unit": meta["unit"],
                "change_kind": kind,
                "value": s_w.values,
                "period_change": chg_w.values,
                "ma_short": ma_s_w.values,
                "ma_long": ma_l_w.values,
                "rolling_std": rstd_w.values,
                "ann_vol": (rstd_w * ANN_FACTOR).values,
                "drawdown": drawdown.values,
                "is_unusual": unusual_w.astype(bool).values,
                "move_direction": direction,
                "trend_state": trend,
            }
        )
        records.append(part)

    long_df = pd.concat(records, ignore_index=True)
    long_df["year"] = long_df["date"].dt.year
    return long_df


def add_regimes(long_df: pd.DataFrame, cleaned: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    reg_s = cleaned.loc[cleaned.index >= START, REGIME_ID]
    q33 = float(reg_s.quantile(1.0 / 3.0))
    q67 = float(reg_s.quantile(2.0 / 3.0))

    def label(v: float) -> str:
        if v <= q33:
            return "Low"
        if v > q67:
            return "High"
        return "Medium"

    reg_map = reg_s.map(label)
    df = long_df.copy()
    df["regime_indicator_value"] = df["date"].map(reg_s)
    df["regime"] = df["date"].map(reg_map)
    cuts = {"regime_series": REGIME_ID, "regime_label": CONFIG["regime_label"], "q33": round(q33, 4), "q67": round(q67, 4)}
    return df, cuts


def build_star_schema(long_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    dates = pd.DataFrame({"date": sorted(long_df["date"].unique())})
    dates["date_key"] = dates["date"].dt.strftime("%Y%m%d").astype(int)
    dates["year"] = dates["date"].dt.year
    dates["quarter"] = "Q" + dates["date"].dt.quarter.astype(str)
    dates["month"] = dates["date"].dt.month
    dates["month_name"] = dates["date"].dt.strftime("%b")
    dates["date_str"] = dates["date"].dt.strftime("%Y-%m-%d")
    dim_date = dates[["date_key", "date_str", "year", "quarter", "month", "month_name"]].copy()

    dim_series = pd.DataFrame(
        [
            {
                "series_id": s["id"],
                "series_name": s["name"],
                "unit": s["unit"],
                "change_kind": s["kind"],
                "frequency": s["freq_label"],
                "is_primary": s["id"] == PRIMARY_ID,
                "is_regime_indicator": s["id"] == REGIME_ID,
            }
            for s in SERIES_LIST
        ]
    )

    fact = long_df.copy()
    fact["date_key"] = fact["date"].dt.strftime("%Y%m%d").astype(int)
    fact["date_str"] = fact["date"].dt.strftime("%Y-%m-%d")
    fact_cols = [
        "date_key",
        "date_str",
        "year",
        "series_id",
        "value",
        "period_change",
        "ma_short",
        "ma_long",
        "rolling_std",
        "ann_vol",
        "drawdown",
        "is_unusual",
        "move_direction",
        "trend_state",
        "regime_indicator_value",
        "regime",
    ]
    fact_observations = fact[fact_cols].copy()
    return dim_date, dim_series, fact_observations


def compute_summaries(long_df: pd.DataFrame, cleaned: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    p_rows = []
    pre_2024 = cleaned.loc[cleaned.index < START]
    for sid in SERIES_IDS:
        meta = SERIES_META[sid]
        g = long_df[long_df["series_id"] == sid].sort_values("date")
        start_val = float(pre_2024[sid].iloc[-1]) if len(pre_2024) > 0 else float(g["value"].iloc[0])
        end_val = float(g["value"].iloc[-1])
        if meta["kind"] == "pct" and start_val > 0:
            total_change = (end_val / start_val) - 1.0
        else:
            total_change = end_val - start_val

        min_idx = g["value"].idxmin()
        max_idx = g["value"].idxmax()
        dd_idx = g["drawdown"].idxmin()
        p_rows.append(
            {
                "series_id": sid,
                "series_name": meta["name"],
                "unit": meta["unit"],
                "change_kind": meta["kind"],
                "start_value": round(start_val, 4),
                "latest_value": round(end_val, 4),
                "total_change": round(total_change, 6),
                "min_value": round(float(g.loc[min_idx, "value"]), 4),
                "min_date": g.loc[min_idx, "date"].strftime("%Y-%m-%d"),
                "max_value": round(float(g.loc[max_idx, "value"]), 4),
                "max_date": g.loc[max_idx, "date"].strftime("%Y-%m-%d"),
                "max_drawdown": round(float(g.loc[dd_idx, "drawdown"]), 6),
                "max_drawdown_date": g.loc[dd_idx, "date"].strftime("%Y-%m-%d"),
                "unusual_days": int(g["is_unusual"].sum()),
                "latest_trend": str(g["trend_state"].iloc[-1]),
                "latest_ma_short": round(float(g["ma_short"].iloc[-1]), 4),
                "latest_ma_long": round(float(g["ma_long"].iloc[-1]), 4),
            }
        )
    period_summary = pd.DataFrame(p_rows)

    y_rows = []
    for sid in SERIES_IDS:
        meta = SERIES_META[sid]
        g_all = long_df[long_df["series_id"] == sid].sort_values("date")
        for yr, g in g_all.groupby("year"):
            g = g.sort_values("date")
            prior = cleaned.loc[cleaned.index < f"{yr}-01-01", sid]
            base_val = float(prior.iloc[-1]) if len(prior) > 0 else float(g["value"].iloc[0])
            end_val = float(g["value"].iloc[-1])
            yr_chg = (end_val / base_val - 1.0) if (meta["kind"] == "pct" and base_val > 0) else (end_val - base_val)
            up_flags = int((g["is_unusual"] & (g["period_change"] > 0)).sum())
            dn_flags = int((g["is_unusual"] & (g["period_change"] < 0)).sum())
            y_rows.append(
                {
                    "series_id": sid,
                    "series_name": meta["name"],
                    "year": int(yr),
                    "obs_count": int(len(g)),
                    "start_value": round(base_val, 4),
                    "end_value": round(end_val, 4),
                    "year_change": round(yr_chg, 6),
                    "avg_value": round(float(g["value"].mean()), 4),
                    "max_drawdown": round(float(g["drawdown"].min()), 6),
                    "unusual_count": int(g["is_unusual"].sum()),
                    "up_flags": up_flags,
                    "down_flags": dn_flags,
                }
            )
    yearly_summary = pd.DataFrame(y_rows)

    r_rows = []
    for sid in SERIES_IDS:
        meta = SERIES_META[sid]
        g_all = long_df[long_df["series_id"] == sid]
        for reg in ["Low", "Medium", "High"]:
            g = g_all[g_all["regime"] == reg]
            if len(g) == 0:
                continue
            r_rows.append(
                {
                    "series_id": sid,
                    "series_name": meta["name"],
                    "regime": reg,
                    "obs_count": int(len(g)),
                    "avg_value": round(float(g["value"].mean()), 4),
                    "avg_change": round(float(g["period_change"].mean()), 6),
                    "avg_abs_change": round(float(g["period_change"].abs().mean()), 6),
                    "unusual_count": int(g["is_unusual"].sum()),
                    "unusual_share": round(float(g["is_unusual"].mean()), 4),
                }
            )
    regime_summary = pd.DataFrame(r_rows)
    return period_summary, yearly_summary, regime_summary


def run_sql_queries() -> dict[str, pd.DataFrame]:
    SQL_OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(":memory:")
    con.execute(f"CREATE VIEW dim_date AS SELECT * FROM read_csv_auto('{PBI / 'dim_date.csv'}');")
    con.execute(f"CREATE VIEW dim_series AS SELECT * FROM read_csv_auto('{PBI / 'dim_series.csv'}');")
    con.execute(f"CREATE VIEW fact_observations AS SELECT * FROM read_csv_auto('{PBI / 'fact_observations.csv'}');")

    results = {}
    for sql_file in sorted(SQL_DIR.glob("*.sql")):
        query = sql_file.read_text()
        df = con.execute(query).df()
        df.to_csv(SQL_OUT / f"{sql_file.stem}.csv", index=False)
        results[sql_file.stem] = df
    con.close()
    return results


def fmt_val(v: float, unit: str) -> str:
    if unit == "%":
        return f"{v:.2f}%"
    if unit == "pp":
        return f"{v:+.2f} pp"
    if unit in ("$", "$/bbl", "$/gal", "$/MMBtu", "$/hr"):
        return "$" + f"{v:,.2f}"
    if abs(v) >= 1000:
        return f"{v:,.1f}"
    return f"{v:.2f}"


def fmt_chg(v: float, kind: str, unit: str) -> str:
    if kind == "pct":
        return f"{v * 100:+.2f}%"
    if unit in ("%", "pp"):
        return f"{v:+.2f} pp"
    if abs(v) >= 1000:
        return f"{v:+,.1f}"
    return f"{v:+.2f}"


def make_charts(
    cleaned: pd.DataFrame,
    long_df: pd.DataFrame,
    period_summary: pd.DataFrame,
    yearly_summary: pd.DataFrame,
    regime_summary: pd.DataFrame,
    log: dict,
    cuts: dict,
) -> None:
    CHARTS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#cbd5e1",
            "axes.grid": True,
            "grid.color": "#e2e8f0",
            "grid.alpha": 0.7,
            "font.size": 10,
            "text.parse_math": False,
        }
    )

    win = cleaned.loc[cleaned.index >= START]
    prim_meta = SERIES_META[PRIMARY_ID]
    prim_g = long_df[long_df["series_id"] == PRIMARY_ID].sort_values("date")
    prim_row = period_summary[period_summary["series_id"] == PRIMARY_ID].iloc[0]

    # Chart 1: Primary trends
    fig, ax = plt.subplots(figsize=(11, 5.2))
    if CONFIG["chart_mode"] == "index":
        plot_ids = [s["id"] for s in SERIES_LIST if s["kind"] == "pct"][:5] or SERIES_IDS[:5]
        for i, sid in enumerate(plot_ids):
            s = win[sid]
            norm = (s / s.iloc[0]) * 100.0
            ax.plot(norm.index, norm.values, label=SERIES_META[sid]["name"], color=PALETTE[i % len(PALETTE)], lw=2.0)
        ax.axhline(100.0, color="#64748b", ls="--", lw=1)
        ax.set_ylabel("Indexed Level (Start of 2024 = 100)")
        ax.set_title(f"{CONFIG['title']} — Indexed Performance (2024-2026)", fontweight="bold", pad=10)
    else:
        plot_ids = SERIES_IDS[:5]
        for i, sid in enumerate(plot_ids):
            s = win[sid]
            ax.plot(s.index, s.values, label=SERIES_META[sid]["name"], color=PALETTE[i % len(PALETTE)], lw=2.0)
        if win[plot_ids].min().min() < 0 < win[plot_ids].max().max():
            ax.axhline(0.0, color="#0f172a", ls="--", lw=1.1)
        ax.set_ylabel(f"Level ({prim_meta['unit']})")
        ax.set_title(f"{CONFIG['title']} — Key Series (2024-2026)", fontweight="bold", pad=10)
    ax.legend(loc="best", frameon=True, fontsize=8.5)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(CHARTS / "01_primary_trends.png", dpi=150)
    plt.close(fig)

    # Chart 2: Moving averages & unusual flags
    fig, ax = plt.subplots(figsize=(11, 5.2))
    ax.plot(prim_g["date"], prim_g["value"], label=prim_meta["name"], color="#0f172a", lw=1.8)
    ax.plot(prim_g["date"], prim_g["ma_short"], label=f"MA({MA_SHORT})", color="#2563eb", lw=1.4, ls="--")
    ax.plot(prim_g["date"], prim_g["ma_long"], label=f"MA({MA_LONG})", color="#d97706", lw=1.5)
    flags = prim_g[prim_g["is_unusual"]]
    if len(flags) > 0:
        ax.scatter(flags["date"], flags["value"], color="#dc2626", s=36, zorder=5, label=f"Unusual moves (n={len(flags)})")
    ax.set_title(f"{prim_meta['name']}: Moving Averages & Unusual-Move Alerts", fontweight="bold", pad=10)
    ax.set_ylabel(prim_meta["unit"])
    ax.legend(loc="best", frameon=True, fontsize=8.5)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(CHARTS / "02_moving_averages_flags.png", dpi=150)
    plt.close(fig)

    # Chart 3: Drawdowns
    fig, ax = plt.subplots(figsize=(11, 5.0))
    for i, sid in enumerate(SERIES_IDS[:4]):
        g = long_df[long_df["series_id"] == sid].sort_values("date")
        if SERIES_META[sid]["kind"] == prim_meta["kind"]:
            y = g["drawdown"] * 100.0 if SERIES_META[sid]["kind"] == "pct" else g["drawdown"]
            ax.plot(g["date"], y, label=SERIES_META[sid]["name"], color=PALETTE[i % len(PALETTE)], lw=1.8)
    ax.axhline(0.0, color="#64748b", ls="--", lw=1)
    ax.set_ylabel("Drawdown from Peak (%)" if prim_meta["kind"] == "pct" else f"Change from Peak ({prim_meta['unit']})")
    ax.set_title(f"{CONFIG['title']} — Drawdowns from Running Peak", fontweight="bold", pad=10)
    ax.legend(loc="best", frameon=True, fontsize=8.5)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(CHARTS / "03_drawdowns.png", dpi=150)
    plt.close(fig)

    # Chart 4: Regime comparison
    fig, ax = plt.subplots(figsize=(10, 4.8))
    reg_sub = regime_summary[regime_summary["series_id"] == PRIMARY_ID]
    reg_order = [r for r in ["Low", "Medium", "High"] if r in set(reg_sub["regime"])]
    reg_sub = reg_sub.set_index("regime").loc[reg_order]
    vals = reg_sub["avg_abs_change"] * 100.0 if prim_meta["kind"] == "pct" else reg_sub["avg_abs_change"]
    colors = ["#059669", "#d97706", "#dc2626"][: len(reg_order)]
    bars = ax.bar(reg_order, vals, color=colors, width=0.52)
    for bar, v, cnt in zip(bars, vals, reg_sub["unusual_count"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{v:.2f}\n({cnt} flags)", ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("Avg |Period Change| (%)" if prim_meta["kind"] == "pct" else f"Avg |Period Change| ({prim_meta['unit']})")
    ax.set_title(f"{prim_meta['name']} Volatility by {CONFIG['regime_label']} Regime (Terciles)", fontweight="bold", pad=10)
    fig.tight_layout()
    fig.savefig(CHARTS / "04_regime_comparison.png", dpi=150)
    plt.close(fig)

    # Chart 5: Yearly breakdown
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    yr_sub = yearly_summary[yearly_summary["series_id"].isin(SERIES_IDS[:4])].copy()
    yr_sub = yr_sub[yr_sub["series_id"].map(lambda s: SERIES_META[s]["kind"] == prim_meta["kind"])]
    yr_sub["plot_val"] = np.where(
        yr_sub["series_id"].map(lambda s: SERIES_META[s]["kind"] == "pct"),
        yr_sub["year_change"] * 100.0,
        yr_sub["year_change"],
    )
    piv = yr_sub.pivot(index="year", columns="series_name", values="plot_val")
    piv.plot(kind="bar", ax=ax, color=PALETTE[: len(piv.columns)], width=0.72)
    ax.axhline(0.0, color="#0f172a", lw=0.9)
    ax.set_ylabel("Calendar-Year Change (%)" if prim_meta["kind"] == "pct" else f"Calendar-Year Change ({prim_meta['unit']})")
    ax.set_title(f"{CONFIG['title']} — Calendar-Year Performance (2024-2026 YTD)", fontweight="bold", pad=10)
    ax.tick_params(axis="x", rotation=0)
    ax.legend(loc="best", frameon=True, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(CHARTS / "05_yearly_breakdown.png", dpi=150)
    plt.close(fig)

    # Chart 0: One-page executive KPI dashboard
    fig = plt.figure(figsize=(15.5, 9.5), facecolor="#f8fafc")
    gs = fig.add_gridspec(3, 2, height_ratios=[0.95, 2.2, 2.0], hspace=0.42, wspace=0.25, left=0.06, right=0.96, top=0.90, bottom=0.07)
    fig.suptitle(f"{CONFIG['title']}  |  2024-2026 Executive Dashboard", fontsize=16, fontweight="bold", color="#0f172a", y=0.965)
    fig.text(
        0.5, 0.928,
        f"Public FRED Data ({log['analysis_start']} to {log['common_end_date']}, {log['obs_in_window']} {FREQ_UNIT})  •  Independent Market & Economic Briefing Portfolio",
        ha="center", fontsize=10, color="#475569",
    )

    kpi_ax = fig.add_subplot(gs[0, :])
    kpi_ax.axis("off")
    kpis = [
        (prim_meta["name"], fmt_val(float(prim_row["latest_value"]), prim_meta["unit"]), f"Trend: {prim_row['latest_trend']}"),
        ("2024-2026 Change", fmt_chg(float(prim_row["total_change"]), prim_meta["kind"], prim_meta["unit"]), f"From {fmt_val(float(prim_row['start_value']), prim_meta['unit'])}"),
        ("Period Range", f"{fmt_val(float(prim_row['min_value']), prim_meta['unit'])} to {fmt_val(float(prim_row['max_value']), prim_meta['unit'])}", f"Peak: {prim_row['max_date']}"),
        ("Unusual-Move Flags", f"{int(prim_row['unusual_days'])} flagged", f"Latest regime: {prim_g['regime'].iloc[-1]}"),
    ]
    for idx, (label, big, sub) in enumerate(kpis):
        x0 = idx * 0.255
        rect = plt.Rectangle((x0, 0.05), 0.235, 0.90, facecolor="white", edgecolor="#cbd5e1", lw=1.2, transform=kpi_ax.transAxes)
        kpi_ax.add_patch(rect)
        kpi_ax.text(x0 + 0.015, 0.72, label, fontsize=9, color="#64748b", fontweight="bold", transform=kpi_ax.transAxes)
        kpi_ax.text(x0 + 0.015, 0.34, big, fontsize=13.5, color="#0f172a", fontweight="bold", transform=kpi_ax.transAxes)
        kpi_ax.text(x0 + 0.015, 0.13, sub, fontsize=8.5, color="#475569", transform=kpi_ax.transAxes)

    ax1 = fig.add_subplot(gs[1, 0])
    ax1.plot(prim_g["date"], prim_g["value"], color="#0f172a", lw=1.6, label=prim_meta["name"])
    ax1.plot(prim_g["date"], prim_g["ma_short"], color="#2563eb", lw=1.2, ls="--", label=f"MA({MA_SHORT})")
    ax1.plot(prim_g["date"], prim_g["ma_long"], color="#d97706", lw=1.3, label=f"MA({MA_LONG})")
    if len(flags) > 0:
        ax1.scatter(flags["date"], flags["value"], color="#dc2626", s=22, zorder=5, label="Unusual")
    ax1.set_title(f"{prim_meta['name']} & Moving Averages", fontsize=11, fontweight="bold")
    ax1.legend(loc="best", fontsize=7.5)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))

    ax2 = fig.add_subplot(gs[1, 1])
    if CONFIG["chart_mode"] == "index":
        p_ids = [s["id"] for s in SERIES_LIST if s["kind"] == "pct"][:4] or SERIES_IDS[:4]
        for i, sid in enumerate(p_ids):
            s = win[sid]
            ax2.plot(s.index, (s / s.iloc[0]) * 100.0, color=PALETTE[i % len(PALETTE)], lw=1.6, label=SERIES_META[sid]["name"][:24])
        ax2.axhline(100.0, color="#94a3b8", ls="--", lw=0.9)
        ax2.set_title("Peer Series (Indexed Start 2024 = 100)", fontsize=11, fontweight="bold")
    else:
        for i, sid in enumerate(SERIES_IDS[:4]):
            ax2.plot(win.index, win[sid], color=PALETTE[i % len(PALETTE)], lw=1.6, label=SERIES_META[sid]["name"][:24])
        ax2.set_title("Key Companion Series", fontsize=11, fontweight="bold")
    ax2.legend(loc="best", fontsize=7.5)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))

    ax3 = fig.add_subplot(gs[2, 0])
    piv.plot(kind="bar", ax=ax3, color=PALETTE[: len(piv.columns)], width=0.72, legend=False)
    ax3.axhline(0.0, color="#0f172a", lw=0.8)
    ax3.set_title("Calendar-Year Change (2024-2026 YTD)", fontsize=11, fontweight="bold")
    ax3.tick_params(axis="x", rotation=0)

    ax4 = fig.add_subplot(gs[2, 1])
    ax4.bar(reg_order, vals, color=colors, width=0.5)
    ax4.set_title(f"Avg |Change| by {CONFIG['regime_label']} Regime", fontsize=11, fontweight="bold")

    fig.savefig(CHARTS / "00_dashboard.png", dpi=150)
    plt.close(fig)


def write_docs(
    period_summary: pd.DataFrame,
    yearly_summary: pd.DataFrame,
    regime_summary: pd.DataFrame,
    log: dict,
    cuts: dict,
    sources_meta: dict,
) -> None:
    prim_meta = SERIES_META[PRIMARY_ID]
    prim_row = period_summary[period_summary["series_id"] == PRIMARY_ID].iloc[0]

    p_lines = [
        "| Series | Start (Pre-2024) | Latest | 2024-2026 Change | Min (Date) | Max (Date) | Unusual Moves | Latest Trend |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in period_summary.iterrows():
        u = r["unit"]
        k = r["change_kind"]
        p_lines.append(
            f"| {r['series_name']} ({BT}{r['series_id']}{BT}) | {fmt_val(r['start_value'], u)} | {fmt_val(r['latest_value'], u)} | "
            f"{fmt_chg(r['total_change'], k, u)} | {fmt_val(r['min_value'], u)} ({r['min_date']}) | "
            f"{fmt_val(r['max_value'], u)} ({r['max_date']}) | {int(r['unusual_days'])} | {r['latest_trend']} |"
        )
    period_md = "\n".join(p_lines)

    y_lines = [
        "| Series | Year | Observations | Start | End | Year Change | Unusual Moves | Up Flags | Down Flags |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r in yearly_summary.iterrows():
        meta = SERIES_META[r["series_id"]]
        u, k = meta["unit"], meta["kind"]
        y_lines.append(
            f"| {r['series_name']} | {int(r['year'])} | {int(r['obs_count'])} | {fmt_val(r['start_value'], u)} | "
            f"{fmt_val(r['end_value'], u)} | {fmt_chg(r['year_change'], k, u)} | {int(r['unusual_count'])} | "
            f"{int(r['up_flags'])} | {int(r['down_flags'])} |"
        )
    yearly_md = "\n".join(y_lines)

    r_lines = [
        "| Series | Regime | Observations | Avg Level | Avg Change | Avg |Change| | Unusual Moves | Share Flagged |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in regime_summary.iterrows():
        meta = SERIES_META[r["series_id"]]
        u, k = meta["unit"], meta["kind"]
        r_lines.append(
            f"| {r['series_name']} | {r['regime']} | {int(r['obs_count'])} | {fmt_val(r['avg_value'], u)} | "
            f"{fmt_chg(r['avg_change'], k, u)} | {fmt_chg(r['avg_abs_change'], k, u)} | {int(r['unusual_count'])} | {r['unusual_share']*100:.1f}% |"
        )
    regime_md = "\n".join(r_lines)

    results_md = f"""# RESULTS: {CONFIG['title']}

*Independent portfolio project built on public data (FRED), Jan 2024 – Dec 2026.*

All numbers below were computed by {BT}python src/pipeline.py{BT} from the raw FRED snapshot in {BT}data/raw/{BT}. Analysis window: **{log['analysis_start']} to {log['common_end_date']}** ({log['obs_in_window']} {FREQ_UNIT}).

## Data cleaning log

- Frequency: **{FREQ}** (warm-up from {BT}{WARMUP_START}{BT})
- Rows loaded (incl. warm-up): **{log['rows_loaded']}**
- Holiday / all-missing rows dropped: **{log['holiday_rows_dropped']}**
- Partial rows after common end date dropped: **{log['partial_rows_after_end_dropped']}**
- Single-series gap values forward-filled: **{log['total_ffilled_cells']}**
- Missing values remaining after cleaning: **{log['missing_values_remaining']}**
- Observations in 2024-2026 analysis window: **{log['obs_in_window']}**

## Period summary ({log['analysis_start']} to {log['common_end_date']})

{period_md}

## Calendar-year breakdown (2024, 2025, 2026 YTD)

{yearly_md}

## Regime analysis ({cuts['regime_label']} terciles)

Tercile cut points computed from {BT}{cuts['regime_series']}{BT} over the analysis window: Low <= **{cuts['q33']}**, Medium, High > **{cuts['q67']}**.

{regime_md}
"""
    (ROOT / "RESULTS.md").write_text(results_md)

    bullet_lines = []
    for _, r in period_summary.iterrows():
        u, k = r["unit"], r["change_kind"]
        bullet_lines.append(
            f"- **{r['series_name']} ({BT}{r['series_id']}{BT})**: latest **{fmt_val(r['latest_value'], u)}** "
            f"({fmt_chg(r['total_change'], k, u)} since end-2023), range {fmt_val(r['min_value'], u)} to {fmt_val(r['max_value'], u)}, "
            f"currently in **{r['latest_trend']}** (MA{MA_SHORT}: {fmt_val(r['latest_ma_short'], u)}, MA{MA_LONG}: {fmt_val(r['latest_ma_long'], u)})."
        )
    watch_md = "\n".join(f"- {w}" for w in CONFIG["watch_items"])
    memo_md = f"""# Market Briefing Memo: {CONFIG['title']}

**As of {log['common_end_date']}**  |  Prepared by Elliot Cassem

*Independent portfolio project built on public data (FRED), Jan 2024 – Dec 2026.*

## Bottom line

As of **{log['common_end_date']}**, **{prim_meta['name']} ({BT}{PRIMARY_ID}{BT})** stood at **{fmt_val(float(prim_row['latest_value']), prim_meta['unit'])}**, a move of **{fmt_chg(float(prim_row['total_change']), prim_meta['kind'], prim_meta['unit'])}** since the end of 2023. Its moving-average trend currently reads **{prim_row['latest_trend']}**, with **{int(prim_row['unusual_days'])}** unusual-move alerts flagged across the {log['obs_in_window']}-{FREQ_UNIT.rstrip('s')} window.

## Current dashboard snapshot

{chr(10).join(bullet_lines)}

## Extremes and risk alerts

- **{prim_meta['name']} period low**: {fmt_val(float(prim_row['min_value']), prim_meta['unit'])} on **{prim_row['min_date']}**.
- **{prim_meta['name']} period high**: {fmt_val(float(prim_row['max_value']), prim_meta['unit'])} on **{prim_row['max_date']}**.
- **Regime thresholds ({cuts['regime_label']})**: Low <= **{cuts['q33']}**, High > **{cuts['q67']}**.

## What to watch

{watch_md}

*Data: Federal Reserve Bank of St. Louis (FRED) series {', '.join(SERIES_IDS)}. Every figure is computed directly by {BT}src/pipeline.py{BT}; see {BT}RESULTS.md{BT}. Portfolio demonstration only; not investment advice.*
"""
    (ROOT / "briefing_memo.md").write_text(memo_md)

    src_lines = [
        "| Series ID | Description | Frequency | FRED Page | Pulled (CT) | Coverage |",
        "|---|---|---|---|---|---|",
    ]
    for s in sources_meta["series"]:
        src_lines.append(
            f"| {BT}{s['series_id']}{BT} | {s['name']} | {s['frequency']} | [{s['series_id']}]({s['url']}) | "
            f"{s['pulled_at_ct']} | {s['first_observation']} to {s['last_observation']} |"
        )
    src_table = "\n".join(src_lines)

    key_bullets = [
        f"- **{log['obs_in_window']} {FREQ_UNIT}** analyzed ({BT}{log['analysis_start']}{BT} to {BT}{log['common_end_date']}{BT}), with **{log['missing_values_remaining']}** missing values remaining after cleaning.",
        f"- **{prim_meta['name']} ({BT}{PRIMARY_ID}{BT})**: latest **{fmt_val(float(prim_row['latest_value']), prim_meta['unit'])}** ({fmt_chg(float(prim_row['total_change']), prim_meta['kind'], prim_meta['unit'])} vs end-2023), currently in **{prim_row['latest_trend']}**.",
        f"- **Period range for {prim_meta['name']}**: low of **{fmt_val(float(prim_row['min_value']), prim_meta['unit'])}** ({prim_row['min_date']}) to high of **{fmt_val(float(prim_row['max_value']), prim_meta['unit'])}** ({prim_row['max_date']}).",
        f"- **Unusual-move alerts**: **{int(prim_row['unusual_days'])}** flagged for {BT}{PRIMARY_ID}{BT} (|change| > 2x prior {VOL_WINDOW}-period std dev).",
    ]
    for _, r in period_summary.iloc[1:3].iterrows():
        key_bullets.append(
            f"- **{r['series_name']} ({BT}{r['series_id']}{BT})**: latest **{fmt_val(r['latest_value'], r['unit'])}** ({fmt_chg(r['total_change'], r['change_kind'], r['unit'])} since end-2023)."
        )

    readme_md = f"""# {CONFIG['title']}

> **Independent portfolio project built on public data (FRED), Jan 2024 – Dec 2026.**

*Related project: [U.S. Equity Market Briefing Dashboard](https://github.com/cassem96-arch/Sapiens-market-briefing-dashboard).*

![Executive Dashboard](charts/00_dashboard.png)

## What this project does

{CONFIG['intro']}

1. **Extract**: Public FRED CSV snapshots archived in {BT}data/raw/{BT} with SHA-256 checksums in {BT}data/raw/SOURCES.json{BT}.
2. **Clean (pandas)**: Aligns all series on one {BT}{FREQ}{BT} calendar, truncates to the common end date ({BT}{log['common_end_date']}{BT}), logs every dropped/forward-filled value, and guarantees zero NaNs.
3. **Transform**: Computes period-over-period changes, {BT}{MA_SHORT}{BT}- and {BT}{MA_LONG}{BT}-period moving averages, rolling volatility, drawdowns from running peak, unusual-move alerts (no look-ahead), and tercile regimes.
4. **Analyze (SQL / DuckDB)**: Five business questions executed with DuckDB SQL over a star schema ({BT}sql/{BT} -> {BT}output/sql_results/{BT}).
5. **Model for Power BI**: Ready-to-load star-schema CSVs ({BT}output/powerbi/dim_date.csv{BT}, {BT}dim_series.csv{BT}, {BT}fact_observations.csv{BT}).
6. **Communicate**: One-page KPI dashboard, five supporting charts, {BT}RESULTS.md{BT}, and a plain-language {BT}briefing_memo.md{BT}.
7. **Test**: 10 {BT}pytest{BT} checks covering checksums, cleaning, metric math, star-schema integrity, and DuckDB SQL reconciliation.

## Key results ({log['analysis_start']} to {log['common_end_date']})

See **[RESULTS.md](RESULTS.md)** for every computed table and **[briefing_memo.md](briefing_memo.md)** for the one-page analyst memo.

{chr(10).join(key_bullets)}

## Charts

### Primary Trends
![Primary Trends](charts/01_primary_trends.png)

### Moving Averages & Unusual-Move Alerts
![Moving Averages and Flags](charts/02_moving_averages_flags.png)

### Drawdowns from Peak
![Drawdowns](charts/03_drawdowns.png)

### Regime Behavior & Calendar-Year Breakdown
![Regime Comparison](charts/04_regime_comparison.png)
![Yearly Breakdown](charts/05_yearly_breakdown.png)

## Data sources

All series come from the Federal Reserve Bank of St. Louis (FRED) CSV endpoint ({BT}https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES_ID>{BT}). Raw files are archived verbatim in {BT}data/raw/{BT} with SHA-256 hashes in {BT}data/raw/SOURCES.json{BT}.

{src_table}

## SQL business questions ({BT}sql/{BT})

| Query | Business Question |
|---|---|
| {BT}q1_yearly_summary.sql{BT} | How did each series perform by calendar year (2024, 2025, 2026 YTD)? |
| {BT}q2_unusual_moves_by_year.sql{BT} | How many unusual moves occurred per series per year (up vs. down)? |
| {BT}q3_extremes_and_drawdowns.sql{BT} | What were each series's period min, max, and deepest drawdown from peak? |
| {BT}q4_regime_performance.sql{BT} | How do series behave across Low, Medium, and High {BT}{CONFIG['regime_label']}{BT} regimes? |
| {BT}q5_latest_snapshot_and_top_moves.sql{BT} | What is the latest trend read and which dates saw the largest single-period moves? |

## Power BI star schema ({BT}output/powerbi/{BT})

Load {BT}dim_date.csv{BT}, {BT}dim_series.csv{BT}, and {BT}fact_observations.csv{BT} into Power BI and relate:
- {BT}fact_observations[date_key]{BT} -> {BT}dim_date[date_key]{BT} (many-to-one)
- {BT}fact_observations[series_id]{BT} -> {BT}dim_series[series_id]{BT} (many-to-one)

## Reproduce locally

{BT3}bash
pip install -r requirements.txt
python src/pipeline.py
pytest -v
{BT3}
"""
    (ROOT / "README.md").write_text(readme_md)


def main() -> dict:
    fetch_raw()
    wide = load_raw()
    cleaned, log = clean(wide)
    long_df = compute_metrics(cleaned)
    long_df, cuts = add_regimes(long_df, cleaned)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    PBI.mkdir(parents=True, exist_ok=True)

    cleaned.to_csv(PROCESSED / "clean_wide.csv")
    long_df.to_csv(PROCESSED / "metrics_long.csv", index=False)

    dim_date, dim_series, fact_obs = build_star_schema(long_df)
    dim_date.to_csv(PBI / "dim_date.csv", index=False)
    dim_series.to_csv(PBI / "dim_series.csv", index=False)
    fact_obs.to_csv(PBI / "fact_observations.csv", index=False)

    period_summary, yearly_summary, regime_summary = compute_summaries(long_df, cleaned)
    period_summary.to_csv(OUT / "period_summary.csv", index=False)
    yearly_summary.to_csv(OUT / "yearly_summary.csv", index=False)
    regime_summary.to_csv(OUT / "regime_summary.csv", index=False)

    run_sql_queries()
    make_charts(cleaned, long_df, period_summary, yearly_summary, regime_summary, log, cuts)

    sources_meta = json.loads((RAW / "SOURCES.json").read_text())
    write_docs(period_summary, yearly_summary, regime_summary, log, cuts, sources_meta)

    summary = {"cleaning": log, "regime_cuts": cuts, "primary_series": PRIMARY_ID}
    (OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    info = main()
    print(json.dumps(info["cleaning"]))
