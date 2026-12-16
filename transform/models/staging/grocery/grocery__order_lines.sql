select
    'grocery'                                                   as brand_id,
    basket_id                                                   as order_id,
    line_id,
    product_id,
    'product'                                                   as line_type,
    quantity,
    if(quantity > 0, gross_amount / quantity, gross_amount)     as unit_price,
    discount_amount,
    gross_amount - discount_amount                              as net_amount
from {{ ref('stg_grocery__transactions') }}
where quarantine_reason is null
