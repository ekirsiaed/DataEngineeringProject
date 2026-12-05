select theatre_code,reporting_year from {{ ref('stg_repertoire') }}
group by theatre_code,reporting_year having count(distinct theatre_name || '|' || ownership_form)>1
