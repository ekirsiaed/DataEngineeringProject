select md5(category_code) as theatre_category_key,
 category_code,category_name,category_description from {{ ref('category_map') }}
