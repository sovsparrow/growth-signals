select
    'marketplace'                        as brand_id,
    i.customer_id                        as customer_id,
    minIf(toNullable(o.ordered_at), o.status = 'completed') as first_order_at,
    'BR'                                 as country
from {{ ref('stg_marketplace__customer_identity') }} i
left join {{ ref('marketplace__orders') }} o on o.customer_id = i.customer_id
group by i.customer_id
