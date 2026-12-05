select reporting_year::integer as year_key,reporting_year::smallint
from (select reporting_year from {{ ref('stg_repertoire') }}
 union select reporting_year from {{ ref('int_national') }}) y
