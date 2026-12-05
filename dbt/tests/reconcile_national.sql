select n.reporting_year,n.category_code,n.classification_code
from {{ ref('int_national') }} n
left join {{ ref('fact_national') }} f on f.national_key=md5(n.reporting_year::text || '|' || n.category_code || '|' || n.classification_code)
where f.national_key is null or f.attendance is distinct from n.attendance_thousands*1000
or f.performance_count is distinct from n.performance_count
