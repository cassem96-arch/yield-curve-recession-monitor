-- Q4: Average level, change, and unusual-move rate across regime terciles
SELECT
    f.series_id,
    s.series_name,
    f.regime,
    COUNT(*) AS obs_count,
    ROUND(AVG(f.value), 4) AS avg_value,
    ROUND(AVG(f.period_change), 6) AS avg_change,
    ROUND(AVG(ABS(f.period_change)), 6) AS avg_abs_change,
    SUM(CASE WHEN f.is_unusual THEN 1 ELSE 0 END) AS unusual_moves
FROM fact_observations f
JOIN dim_series s ON f.series_id = s.series_id
GROUP BY f.series_id, s.series_name, f.regime
ORDER BY f.series_id,
    CASE f.regime WHEN 'Low' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END;
