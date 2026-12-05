SELECT
    p.text_origin_group,
    SUM(f.attendance) AS total_attendance,
    SUM(f.performance_count) AS total_performances,
    ROUND(
        SUM(f.attendance)::NUMERIC
        / NULLIF(SUM(f.performance_count), 0),
        2
    ) AS attendance_per_performance
FROM gold.fact_repertoire f
JOIN gold.dim_production p ON p.production_key = f.production_key
WHERE p.text_origin_group IN ('Estonian', 'Foreign')
  AND f.attendance IS NOT NULL
  AND f.performance_count IS NOT NULL
GROUP BY p.text_origin_group
HAVING SUM(f.performance_count) > 0;
