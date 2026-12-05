select md5(classification_code) as classification_key,
 classification_code,classification_name,reporting_level,
 nullif(production_type_code,'') as production_type_code,production_type_name
from {{ ref('classification_map') }}
