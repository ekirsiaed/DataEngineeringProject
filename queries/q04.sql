SELECT
    a.audience_group,
    SUM(f.ticket_revenue_eur) AS total_ticket_revenue_eur,
    SUM(f.performance_count) AS covered_performances,
    ROUND(
        SUM(f.ticket_revenue_eur)
        / NULLIF(SUM(f.performance_count), 0),
        2
    ) AS ticket_revenue_per_performance_eur
FROM gold.fact_repertoire f
JOIN gold.dim_audience a ON a.audience_key = f.audience_key
WHERE f.ticket_revenue_eur IS NOT NULL
  AND f.performance_count IS NOT NULL
GROUP BY a.audience_group
HAVING SUM(f.performance_count) > 0
ORDER BY ticket_revenue_per_performance_eur DESC;
