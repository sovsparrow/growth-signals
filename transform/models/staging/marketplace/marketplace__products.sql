select
    'marketplace'                                                    as brand_id,
    p.product_id                                                     as product_id,
    cast(null as Nullable(String))                                   as name,
    coalesce(t.product_category_name_english, p.product_category_name) as category
from {{ source('raw_marketplace', 'products') }} p
left join {{ source('raw_marketplace', 'category_translation') }} t
    on t.product_category_name = p.product_category_name
