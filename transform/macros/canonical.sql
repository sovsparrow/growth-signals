{#
  The canonical contract (contracts/canonical_v1.yml) as column lists, and the union that
  maps every brand into it. A canonical model is one line: {{ canonical_union('orders') }}.
  Adding a brand means writing <brand>__<table> models and adding the brand to var('brands').
#}

{% macro canonical_columns() %}
  {{ return({
    'customers': [
      ('brand_id', 'String'), ('customer_id', 'String'),
      ('first_order_at', "Nullable(DateTime64(3, 'UTC'))"), ('country', 'Nullable(String)')],
    'orders': [
      ('brand_id', 'String'), ('order_id', 'String'), ('customer_id', 'Nullable(String)'),
      ('ordered_at', "DateTime64(3, 'UTC')"), ('status', 'String'), ('channel', 'Nullable(String)'),
      ('store_id', 'Nullable(String)'), ('gross_amount', 'Decimal(18, 4)'),
      ('discount_amount', 'Decimal(18, 4)'), ('shipping_amount', 'Decimal(18, 4)'),
      ('net_amount', 'Decimal(18, 4)'), ('item_count', 'Int64')],
    'order_lines': [
      ('brand_id', 'String'), ('order_id', 'String'), ('line_id', 'String'),
      ('product_id', 'Nullable(String)'), ('line_type', 'String'), ('quantity', 'Int64'),
      ('unit_price', 'Decimal(18, 4)'), ('discount_amount', 'Decimal(18, 4)'),
      ('net_amount', 'Decimal(18, 4)')],
    'refunds': [
      ('brand_id', 'String'), ('refund_id', 'String'), ('order_id', 'Nullable(String)'),
      ('customer_id', 'Nullable(String)'), ('refunded_at', "DateTime64(3, 'UTC')"),
      ('amount', 'Decimal(18, 4)')],
    'products': [
      ('brand_id', 'String'), ('product_id', 'String'), ('name', 'Nullable(String)'),
      ('category', 'Nullable(String)')],
  }) }}
{% endmacro %}

{% macro canonical_union(table) %}
  {%- set columns = canonical_columns()[table] -%}
  {%- for brand in var('brands') %}
    select
      {%- for name, type in columns %}
      cast({{ name }} as {{ type }}) as {{ name }}{{ ',' if not loop.last }}
      {%- endfor %}
    from {{ ref(brand ~ '__' ~ table) }}
    {{ 'union all' if not loop.last }}
  {%- endfor %}
{% endmacro %}
