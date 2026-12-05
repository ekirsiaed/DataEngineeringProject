with annual as (
 select distinct reporting_year,theatre_code,theatre_name,ownership_form
 from {{ ref('stg_repertoire') }}
), flags as (
 select *,case when lag(theatre_name || '|' || ownership_form) over
  (partition by theatre_code order by reporting_year)
  is distinct from theatre_name || '|' || ownership_form then 1 else 0 end as changed
 from annual
), islands as (
 select *,sum(changed) over(partition by theatre_code order by reporting_year) as version
 from flags
), versions as (
 select theatre_code,theatre_name,ownership_form,version,min(reporting_year) as valid_from_year
 from islands group by theatre_code,theatre_name,ownership_form,version
), validity as (
 select *,lead(valid_from_year) over(partition by theatre_code order by valid_from_year) as valid_to_year
 from versions
)
select md5(theatre_code || '|' || valid_from_year::text) as theatre_key,
 theatre_code,theatre_name,ownership_form,valid_from_year,valid_to_year,
 valid_to_year is null as is_current from validity
