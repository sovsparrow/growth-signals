select
    'giftware'                                         as brand_id,
    invoice                                            as refund_id,
    cast(null as Nullable(String))                     as order_id,
    any(customer_id)                                   as customer_id,
    min(invoiced_at)                                   as refunded_at,
    sum(abs(unit_price) * abs(quantity))               as amount
from {{ ref('stg_giftware__invoice_lines') }}
where quarantine_reason is null and document_type = 'refund'
group by invoice
