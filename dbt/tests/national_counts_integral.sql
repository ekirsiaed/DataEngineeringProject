select * from {{ ref('stg_national_observation') }}
where indicator_code in ('1','2','3','4') and (value<0 or value<>trunc(value))
