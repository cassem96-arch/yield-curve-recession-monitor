-- Q2: Unusual-move alerts by series and calendar year (up vs. down)
SELECT
    f.series_id,
    s.series_name,
    d.year,
    SUM(CASE WHEN f.is_unusual THEN 1 ELSE 0 END) AS total_unusual,
    SUM(CASE WHEN f.is_unusual AND f.move_direction = 'Up' THEN 1 ELSE 0 END) AS up_flags,
    SUM(CASE WHEN f.is_unusual AND f.move_direction = 'Down' THEN 1 ELSE 0 END) AS down_flags
FROM fact_observations f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_series s ON f.series_id = s.series_id
GROUP BY f.series_id, s.series_name, d.year
ORDER BY f.series_id, d.year;
