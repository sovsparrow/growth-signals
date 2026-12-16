{{ config(order_by='(brand_id, order_id, line_id)') }}
{{ canonical_union('order_lines') }}
