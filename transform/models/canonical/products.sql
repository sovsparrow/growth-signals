{{ config(order_by='(brand_id, product_id)') }}
{{ canonical_union('products') }}
