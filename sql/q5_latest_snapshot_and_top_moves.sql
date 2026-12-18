-- Q5: Top 10 largest absolute single-period moves for the primary series
SELECT
    f.date_str,
    f.series_id,
    s.series_name,
    ROUND(f.value, 4) AS value,
    ROUND(f.period_change, 6) AS period_change,
    f.move_direction,
    f.trend_state,
    f.regime,
    f.is_unusual
FROM fact_observations f
JOIN dim_series s ON f.series_id = s.series_id
WHERE s.is_primary = TRUE
ORDER BY ABS(f.period_change) DESC
LIMIT 10;
