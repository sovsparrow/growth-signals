-- Each item is a product line. Freight is charged per item, so it becomes a shipping line.
select 'marketplace' as brand_id, order_id, order_item_id as line_id, product_id, 'product' as line_type,
       toInt64(1) as quantity, {{ money('price') }} as unit_price, toDecimal64(0, 4) as discount_amount,
       unit_price as net_amount
from {{ source('raw_marketplace', 'order_items') }}
union all
select 'marketplace', order_id, concat(order_item_id, '-freight'), null, 'shipping',
       toInt64(1), {{ money('freight_value') }}, toDecimal64(0, 4), {{ money('freight_value') }}
from {{ source('raw_marketplace', 'order_items') }}
where toFloat64(freight_value) > 0
