-- One basket is one order. Every basket has one household, one store and one day.
select
    'grocery'                          as brand_id,
    basket_id                          as order_id,
    any(customer_id)                   as customer_id,
    min(purchased_at)                  as ordered_at,
    'completed'                        as status,
    'store'                            as channel,
    any(store_id)                      as store_id,
    sum(gross_amount)                  as gross_amount,
    sum(discount_amount)               as discount_amount,
    toDecimal64(0, 4)                  as shipping_amount,
    gross_amount - discount_amount     as net_amount,
    sum(quantity)                      as item_count
from {{ ref('stg_grocery__transactions') }}
where quarantine_reason is null
group by basket_id
