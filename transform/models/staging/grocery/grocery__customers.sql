select
    'grocery'                         as brand_id,
    customer_id,
    min(purchased_at)                 as first_order_at,
    cast(null as Nullable(String))    as country
from {{ ref('stg_grocery__transactions') }}
where quarantine_reason is null
group by customer_id
