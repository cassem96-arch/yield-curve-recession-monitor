"""Automated pytest checks for the data pipeline, star schema, and SQL outputs."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import pipeline as pl  # noqa: E402


@pytest.fixture(scope="module")
def pipeline_data():
    wide = pl.load_raw()
    cleaned, log = pl.clean(wide)
    long_df = pl.compute_metrics(cleaned)
    long_df, cuts = pl.add_regimes(long_df, cleaned)
    return wide, cleaned, log, long_df, cuts


def test_raw_files_and_checksums():
    sources = json.loads((pl.RAW / "SOURCES.json").read_text())
    by_id = {s["series_id"]: s for s in sources["series"]}
    for sid in pl.SERIES_IDS:
        p = pl.RAW / f"{sid}.csv"
        assert p.exists() and p.stat().st_size > 50
        actual_sha = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual_sha == by_id[sid]["sha256"]


def test_cleaning_zero_nans_and_valid_window(pipeline_data):
    _, cleaned, log, _, _ = pipeline_data
    assert log["missing_values_remaining"] == 0
    assert not cleaned.isna().any().any()
    assert log["obs_in_window"] > 0
    assert cleaned.index.max() == pd.Timestamp(log["common_end_date"])


def test_period_change_matches_manual(pipeline_data):
    _, cleaned, _, long_df, _ = pipeline_data
    sid = pl.PRIMARY_ID
    meta = pl.SERIES_META[sid]
    g = long_df[long_df["series_id"] == sid].sort_values("date")
    expected = (
        cleaned[sid].pct_change().reindex(g["date"]).values
        if meta["kind"] == "pct"
        else cleaned[sid].diff().reindex(g["date"]).values
    )
    np.testing.assert_allclose(g["period_change"].values, expected, rtol=1e-10, atol=1e-12)


def test_moving_averages_full_and_exact(pipeline_data):
    _, cleaned, _, long_df, _ = pipeline_data
    assert long_df[["ma_short", "ma_long"]].notna().all().all()
    g = long_df[long_df["series_id"] == pl.PRIMARY_ID].sort_values("date")
    last_dt = g["date"].iloc[-1]
    manual_long = cleaned[pl.PRIMARY_ID].loc[:last_dt].iloc[-pl.MA_LONG :].mean()
    assert g["ma_long"].iloc[-1] == pytest.approx(manual_long, rel=1e-9)


def test_unusual_flag_no_lookahead(pipeline_data):
    _, cleaned, _, long_df, _ = pipeline_data
    sid = pl.PRIMARY_ID
    meta = pl.SERIES_META[sid]
    chg = cleaned[sid].pct_change() if meta["kind"] == "pct" else cleaned[sid].diff()
    prev_std = chg.rolling(pl.VOL_WINDOW, min_periods=2).std().shift(1)
    expected = ((prev_std > 0) & (chg.abs() > pl.FLAG_MULT * prev_std)) | (
        (prev_std == 0) & (chg.abs() > 0)
    )
    g = long_df[long_df["series_id"] == sid].sort_values("date")
    exp_w = expected.reindex(g["date"]).fillna(False).astype(bool).values
    assert np.array_equal(g["is_unusual"].values, exp_w)


def test_drawdown_non_positive(pipeline_data):
    _, _, _, long_df, _ = pipeline_data
    assert (long_df["drawdown"] <= 1e-12).all()


def test_regimes_valid_labels(pipeline_data):
    _, _, _, long_df, cuts = pipeline_data
    assert set(long_df["regime"].unique()).issubset({"Low", "Medium", "High"})
    assert cuts["q33"] <= cuts["q67"]


def test_star_schema_referential_integrity():
    dim_date = pd.read_csv(pl.PBI / "dim_date.csv")
    dim_series = pd.read_csv(pl.PBI / "dim_series.csv")
    fact = pd.read_csv(pl.PBI / "fact_observations.csv")
    assert set(fact["date_key"]).issubset(set(dim_date["date_key"]))
    assert set(fact["series_id"]).issubset(set(dim_series["series_id"]))
    assert not fact.duplicated(subset=["date_key", "series_id"]).any()
    assert len(dim_series) == len(pl.SERIES_IDS)


def test_sql_results_reconcile_with_pandas():
    q1 = pd.read_csv(pl.SQL_OUT / "q1_yearly_summary.csv")
    yr = pd.read_csv(pl.OUT / "yearly_summary.csv")
    merged = q1.merge(yr, on=["series_id", "year"])
    assert len(merged) == len(yr)
    assert (merged["obs_count_x"] == merged["obs_count_y"]).all()
    assert (merged["unusual_moves"] == merged["unusual_count"]).all()


def test_outputs_charts_and_docs_exist():
    expected_charts = [
        "00_dashboard.png",
        "01_primary_trends.png",
        "02_moving_averages_flags.png",
        "03_drawdowns.png",
        "04_regime_comparison.png",
        "05_yearly_breakdown.png",
    ]
    for name in expected_charts:
        p = pl.CHARTS / name
        assert p.exists() and p.stat().st_size > 10_000
    for doc in ["README.md", "RESULTS.md", "briefing_memo.md"]:
        p = ROOT / doc
        assert p.exists() and p.stat().st_size > 500
