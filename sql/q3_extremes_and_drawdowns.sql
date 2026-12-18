-- Q3: Full-period extremes and deepest drawdown from running peak
SELECT
    f.series_id,
    s.series_name,
    ROUND(MIN(f.value), 4) AS period_min,
    ROUND(MAX(f.value), 4) AS period_max,
    ROUND(MIN(f.drawdown), 6) AS worst_drawdown,
    ARG_MIN(f.date_str, f.drawdown) AS worst_drawdown_date
FROM fact_observations f
JOIN dim_series s ON f.series_id = s.series_id
GROUP BY f.series_id, s.series_name
ORDER BY f.series_id;
