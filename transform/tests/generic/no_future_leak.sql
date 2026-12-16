{% test no_future_leak(model) %}
-- Point-in-time check: no feature row may have seen an order on or after its as_of.
select * from {{ model }} where last_order_at >= as_of
{% endtest %}
