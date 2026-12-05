{{ config(indexes=[{'columns':['year_key']},
 {'columns':['year_key','theatre_category_key','classification_key'],'unique':true}]) }}
select md5(n.reporting_year::text || '|' || n.category_code || '|' || n.classification_code) as national_key,
 y.year_key,cat.theatre_category_key,c.classification_key,
 n.performance_count::integer,
 (n.attendance_thousands*1000)::numeric(18,3) as attendance,
 n.attendance_thousands,n.production_count::integer,n.new_production_count::integer,
 n.guest_performance_count::integer,n.attendance_per_1000_inhabitants,n.average_ticket_price_eur
from {{ ref('int_national') }} n
join {{ ref('dim_year') }} y on y.reporting_year=n.reporting_year
join {{ ref('dim_theatre_category') }} cat using(category_code)
join {{ ref('dim_classification') }} c using(classification_code)
