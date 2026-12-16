{{ config(order_by='(brand_id, order_id)') }}
{{ canonical_union('orders') }}
