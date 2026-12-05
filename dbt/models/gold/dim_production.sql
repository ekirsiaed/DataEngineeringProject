select distinct on(production_code)
 md5(production_code) as production_key,production_code,production_title,
 author_credit,text_origin,text_origin_group,premiere_date
from {{ ref('stg_repertoire') }}
order by production_code,reporting_year desc
