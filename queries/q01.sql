SELECT
    c.classification_name AS genre,
    SUM(f.attendance) AS total_attendance,
    SUM(f.ticket_revenue_eur) AS total_ticket_revenue_eur
FROM gold.fact_repertoire f
JOIN gold.dim_classification c
    ON c.classification_key = f.classification_key
WHERE c.reporting_level = 'genre'
GROUP BY c.classification_key, c.classification_name
ORDER BY total_attendance DESC NULLS LAST,
         total_ticket_revenue_eur DESC NULLS LAST;
