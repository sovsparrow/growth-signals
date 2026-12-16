-- The source has no returns or credit notes. An empty mapping keeps the union explicit.
select
    'grocery' as brand_id, '' as refund_id, cast(null as Nullable(String)) as order_id,
    cast(null as Nullable(String)) as customer_id, now64(3, 'UTC') as refunded_at,
    toDecimal64(0, 4) as amount
where 0
