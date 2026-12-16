select
    'giftware'                                       as brand_id,
    invoice                                          as order_id,
    line_id,
    if(line_type = 'product', stock_code, null)      as product_id,
    line_type,
    quantity,
    abs(unit_price)                                  as unit_price,
    if(line_type = 'discount', abs(unit_price) * abs(quantity), toDecimal64(0, 4)) as discount_amount,
    abs(unit_price) * quantity - discount_amount     as net_amount
from {{ ref('stg_giftware__invoice_lines') }}
where quarantine_reason is null and document_type = 'order'
