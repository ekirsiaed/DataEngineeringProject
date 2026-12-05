select a.theatre_key,b.theatre_key as overlapping_key
from {{ ref('dim_theatre') }} a join {{ ref('dim_theatre') }} b
on a.theatre_code=b.theatre_code and a.theatre_key<b.theatre_key
and a.valid_from_year<coalesce(b.valid_to_year,9999)
and b.valid_from_year<coalesce(a.valid_to_year,9999)
