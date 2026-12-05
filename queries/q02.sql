SELECT
    t.theatre_code,
    p.production_code,
    p.production_title,
    SUM(f.attendance) AS total_attendance,
    SUM(f.performance_count) AS total_performances,
    ROUND(
        SUM(f.attendance)::NUMERIC
        / NULLIF(SUM(f.performance_count), 0),
        2
    ) AS attendance_per_performance
FROM gold.fact_repertoire f
JOIN gold.dim_theatre t ON t.theatre_key = f.theatre_key
JOIN gold.dim_production p ON p.production_key = f.production_key
WHERE f.attendance IS NOT NULL
  AND f.performance_count IS NOT NULL
GROUP BY t.theatre_code, p.production_code, p.production_title
HAVING SUM(f.performance_count) > 0
ORDER BY attendance_per_performance DESC
LIMIT 20;
