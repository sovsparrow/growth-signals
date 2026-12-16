-- 1,232 stock codes have more than one description over time. Keep the most recent one.
select
    'giftware'                                             as brand_id,
    stock_code                                             as product_id,
    argMaxIf(description, invoiced_at, description is not null) as name,
    cast(null as Nullable(String))                         as category
from {{ ref('stg_giftware__invoice_lines') }}
where quarantine_reason is null and line_type = 'product'
group by stock_code
