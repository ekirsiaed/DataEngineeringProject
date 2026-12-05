select md5(audience_code) as audience_key,audience_code,
 audience_code as audience_name,audience_code as audience_description,audience_group
from {{ ref('audience_map') }}
