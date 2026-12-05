{{ config(indexes=[{'columns':['year_key']},
 {'columns':['year_key','theatre_key','production_key'],'unique':true}]) }}
select s.record_key as repertoire_key,y.year_key,t.theatre_key,p.production_key,
 c.classification_key,a.audience_key,cat.theatre_category_key,
 s.performance_count,s.attendance,s.online_attendance,s.ticket_revenue_eur
from {{ ref('stg_repertoire') }} s
join {{ ref('dim_year') }} y on y.reporting_year=s.reporting_year
join {{ ref('dim_theatre') }} t on t.theatre_code=s.theatre_code
 and s.reporting_year>=t.valid_from_year
 and (t.valid_to_year is null or s.reporting_year<t.valid_to_year)
join {{ ref('dim_production') }} p using(production_code)
join {{ ref('dim_classification') }} c using(classification_code)
join {{ ref('dim_audience') }} a on a.audience_code=s.audience
join {{ ref('dim_theatre_category') }} cat using(category_code)
