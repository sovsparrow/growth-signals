{{ config(order_by='(brand_id, refund_id)') }}
{{ canonical_union('refunds') }}
