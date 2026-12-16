-- One invoice is one order. Cancellations are separate 'C' invoices that do not say which
-- invoice they cancel, so giftware orders are all 'completed' and credit notes go to refunds.
select
    'giftware'                                                       as brand_id,
    invoice                                                          as order_id,
    any(customer_id)                                                 as customer_id,
    min(invoiced_at)                                                 as ordered_at,
    'completed'                                                      as status,
    'online'                                                         as channel,
    cast(null as Nullable(String))                                   as store_id,
    ifNull(sumIf(abs(unit_price) * quantity, line_type = 'product'), 0)         as gross_amount,
    ifNull(sumIf(abs(unit_price) * abs(quantity), line_type = 'discount'), 0)   as discount_amount,
    ifNull(sumIf(abs(unit_price) * quantity, line_type = 'shipping'), 0)        as shipping_amount,
    gross_amount - discount_amount + shipping_amount                 as net_amount,
    ifNull(sumIf(quantity, line_type = 'product'), 0)                           as item_count
from {{ ref('stg_giftware__invoice_lines') }}
where quarantine_reason is null and document_type = 'order'
group by invoice
