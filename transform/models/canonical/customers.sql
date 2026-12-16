{{ config(order_by='(brand_id, customer_id)') }}
{{ canonical_union('customers') }}
