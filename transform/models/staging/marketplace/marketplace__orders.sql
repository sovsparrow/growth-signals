with items as (
    select order_id, sum({{ money('price') }}) as gross, sum({{ money('freight_value') }}) as freight, count() as n_items
    from {{ source('raw_marketplace', 'order_items') }}
    group by order_id
),
vouchers as (
    -- A voucher is the only promotion in the source. It is paid as a payment type, so the
    -- order's discount is the voucher value, capped at the order's product value.
    select order_id, sum({{ money('payment_value') }}) as voucher
    from {{ source('raw_marketplace', 'order_payments') }}
    where payment_type = 'voucher'
    group by order_id
)
select
    'marketplace'                                                     as brand_id,
    o.order_id                                                        as order_id,
    i.customer_id                                                     as customer_id,
    {{ local_to_utc('o.order_purchase_timestamp', 'America/Sao_Paulo') }} as ordered_at,
    if(o.order_status in ('canceled', 'unavailable'), 'cancelled', 'completed') as status,
    'marketplace'                                                     as channel,
    cast(null as Nullable(String))                                    as store_id,
    ifNull(items.gross, toDecimal64(0, 4))                            as gross_amount,
    least(ifNull(v.voucher, toDecimal64(0, 4)), gross_amount)         as discount_amount,
    ifNull(items.freight, toDecimal64(0, 4))                          as shipping_amount,
    gross_amount - discount_amount + shipping_amount                  as net_amount,
    toInt64(ifNull(items.n_items, 0))                                 as item_count
from {{ source('raw_marketplace', 'orders') }} o
left join {{ ref('stg_marketplace__customer_identity') }} i on i.source_customer_id = o.customer_id
left join items on items.order_id = o.order_id
left join vouchers v on v.order_id = o.order_id
