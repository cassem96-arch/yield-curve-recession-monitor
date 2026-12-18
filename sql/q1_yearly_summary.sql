-- Q1: Calendar-year level summary and unusual move counts per series
SELECT
    f.series_id,
    s.series_name,
    d.year,
    COUNT(*) AS obs_count,
    ROUND(MIN(f.value), 4) AS min_value,
    ROUND(AVG(f.value), 4) AS avg_value,
    ROUND(MAX(f.value), 4) AS max_value,
    SUM(CASE WHEN f.is_unusual THEN 1 ELSE 0 END) AS unusual_moves
FROM fact_observations f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_series s ON f.series_id = s.series_id
GROUP BY f.series_id, s.series_name, d.year
ORDER BY f.series_id, d.year;
