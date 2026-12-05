with coordinates as (
 select p.reporting_year, r.source_sha256, r.payload,
 cat.key as category_code, cl.key as classification_code, ind.key as indicator_code,
 (((y.value::text::integer * (r.payload->'size'->>1)::integer
    + cat.value::text::integer) * (r.payload->'size'->>2)::integer
    + cl.value::text::integer) * (r.payload->'size'->>3)::integer
    + ind.value::text::integer) as pos
 from {{ source('bronze','national_partition') }} p
 join {{ source('bronze','national_response') }} r using(source_sha256)
 cross join lateral jsonb_each(r.payload#>'{dimension,Aasta,category,index}') y
 cross join lateral jsonb_each(r.payload#>'{dimension,Kategooria,category,index}') cat
 cross join lateral jsonb_each(r.payload#>'{dimension,Lavastuse liik / žanr,category,index}') cl
 cross join lateral jsonb_each(r.payload#>'{dimension,Näitaja,category,index}') ind
 where y.key::integer=p.reporting_year
)
select reporting_year, category_code, 'N:' || classification_code as classification_code,
 indicator_code, source_sha256,
 (case when jsonb_typeof(payload->'value')='array'
  then payload->'value'->>pos else payload->'value'->>(pos::text) end)::numeric as value,
 case when jsonb_typeof(payload->'status')='array' then payload->'status'->>pos
      when jsonb_typeof(payload->'status')='object' then payload->'status'->>(pos::text)
      when jsonb_typeof(payload->'status')='string' then payload->>'status' end as source_status
from coordinates
