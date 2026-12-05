SELECT
    t.theatre_name,
    y.reporting_year,
    SUM(f.attendance) AS annual_attendance,
    SUM(f.ticket_revenue_eur) AS annual_ticket_revenue_eur
FROM gold.fact_repertoire f
JOIN gold.dim_theatre t ON t.theatre_key = f.theatre_key
JOIN gold.dim_year y ON y.year_key = f.year_key
GROUP BY t.theatre_code, t.theatre_name, y.reporting_year
ORDER BY t.theatre_name, y.reporting_year;