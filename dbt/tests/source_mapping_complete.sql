select s.record_key from {{ ref('stg_repertoire') }} s
left join {{ ref('classification_map') }} c using(classification_code)
where c.classification_code is null or s.category_code is null
or s.text_origin_group is null or s.audience_group is null
