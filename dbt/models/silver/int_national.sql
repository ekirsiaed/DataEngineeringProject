select reporting_year,category_code,classification_code,
 max(value) filter(where indicator_code='1') as production_count,
 max(value) filter(where indicator_code='2') as new_production_count,
 max(value) filter(where indicator_code='3') as performance_count,
 max(value) filter(where indicator_code='4') as guest_performance_count,
 max(value) filter(where indicator_code='5') as attendance_thousands,
 max(value) filter(where indicator_code='6') as attendance_per_1000_inhabitants,
 max(value) filter(where indicator_code='7') as average_ticket_price_eur
from {{ ref('stg_national_observation') }}
group by reporting_year,category_code,classification_code
