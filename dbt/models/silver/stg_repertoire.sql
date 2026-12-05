with typed as (
 select reporting_year, record_key, source_sha256,
 payload->>'theatre_name' as theatre_name,
 payload->>'ownership_form' as ownership_form,
 payload->>'production_title' as production_title,
 payload->>'author_credit' as author_credit,
 payload->>'text_origin' as text_origin,
 (payload->>'premiere_date')::date as premiere_date,
 payload->>'production_type' as production_type,
 coalesce(payload->>'genre','[unknown]') as genre,
 payload->>'audience' as audience,
 (payload->>'performance_count')::integer as performance_count,
 (payload->>'attendance')::bigint as attendance,
 (payload->>'online_attendance')::bigint as online_attendance,
 (payload->>'ticket_revenue_eur')::numeric(16,2) as ticket_revenue_eur
 from {{ source('bronze','repertoire') }}
)
select t.*,
 md5(lower(trim(t.theatre_name))) as theatre_code,
 md5(lower(trim(t.theatre_name)) || '|' || t.production_title || '|' || coalesce(t.premiere_date::text,'unknown')) as production_code,
 o.category_code,
 'R:' || t.production_type || '|' || t.genre as classification_code,
 om.text_origin_group,
 a.audience_group
from typed t
left join {{ ref('ownership_map') }} o using(ownership_form)
left join {{ ref('origin_map') }} om using(text_origin)
left join {{ ref('audience_map') }} a on a.audience_code=t.audience
