select reporting_year,category_code,classification_code,indicator_code
from {{ ref('stg_national_observation') }} group by 1,2,3,4 having count(*)>1
