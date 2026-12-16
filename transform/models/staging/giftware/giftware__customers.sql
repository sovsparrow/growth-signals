select
    'giftware'                                          as brand_id,
    customer_id,
    minIf(toNullable(invoiced_at), document_type = 'order') as first_order_at,
    argMax(country, invoiced_at)                        as country
from {{ ref('stg_giftware__invoice_lines') }}
where quarantine_reason is null and customer_id is not null
group by customer_id
