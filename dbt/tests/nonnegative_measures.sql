select repertoire_key from {{ ref('fact_repertoire') }} where
 performance_count<0 or attendance<0 or online_attendance<0 or ticket_revenue_eur<0
