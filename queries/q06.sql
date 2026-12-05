-- Compare five consistent non-circus production types with the national total category.
-- Source scope/rounding differences remain; no forced equality of source totals.
with types as (
 select production_type_code,production_type_name
 from gold.dim_classification
 where classification_code in ('N:2','N:7','N:12','N:22','N:26')
), theatre_years as (
 select distinct f.year_key,t.theatre_code,t.theatre_name
 from gold.fact_repertoire f
 join gold.dim_theatre t using(theatre_key)
), annual as (
 select f.year_key,t.theatre_code,c.production_type_code,
        sum(f.attendance) attendance
 from gold.fact_repertoire f
 join gold.dim_theatre t using(theatre_key)
 join gold.dim_classification c using(classification_key)
 where c.production_type_code in ('2','7','12','22','26')
 group by 1,2,3
), grid as (
 select y.*,ty.production_type_code,ty.production_type_name,
        coalesce(a.attendance,0) attendance
 from theatre_years y
 cross join types ty
 left join annual a using(year_key,theatre_code,production_type_code)
), theatre_share as (
 select *,
        100.0*attendance/nullif(
            sum(attendance) over(partition by year_key,theatre_code),0
        ) share
 from grid
), national as (
 select f.year_key,c.production_type_code,f.attendance
 from gold.fact_national f
 join gold.dim_classification c using(classification_key)
 join gold.dim_theatre_category cat using(theatre_category_key)
 where cat.category_code='1'
   and c.classification_code in ('N:2','N:7','N:12','N:22','N:26')
), national_share as (
 select *,
        count(attendance) over(partition by year_key)=5 as complete,
        100.0*attendance/nullif(
            sum(attendance) over(partition by year_key),0
        ) share
 from national
)
select t.year_key as reporting_year,
       t.theatre_name,
       t.production_type_name,
       round(t.share,2) theatre_share_pct,
       case when n.complete then round(n.share,2) end national_share_pct,
       case when n.complete then round(t.share-n.share,2) end
           difference_percentage_points,
       coalesce(n.complete,false) as national_coverage_complete
from theatre_share t
left join national_share n using(year_key,production_type_code)
order by reporting_year,theatre_name,production_type_name;