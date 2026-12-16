{{ config(order_by='(brand_id, as_of, customer_id)') }}
{#
  Point-in-time customer features. One row per brand, customer and as_of date.

  Every feature uses only orders placed strictly before as_of. That is what "point in time
  correct" means: a model trained on the row for 2011-06-01 sees what we knew on
  2011-06-01 and nothing after. What happened after as_of lives in customer_outcomes,
  a separate table, so a feature can never read the future by accident.

  as_of dates are every 30 days back from the day after the brand's last order. The newest
  one (is_current) is what gets scored today. The older ones are history for calibration.
#}
with bounds as (
    select brand_id, min(ordered_at) as first_at, max(ordered_at) as last_at
    from {{ ref('orders') }}
    where status = 'completed'
    group by brand_id
),

snapshots as (
    select
        brand_id,
        toDateTime64(toStartOfDay(last_at), 3, 'UTC') + toIntervalDay(1) - toIntervalDay(30 * n) as as_of,
        n = 0 as is_current
    from bounds
    array join range(0, 25) as n
    where as_of >= first_at + toIntervalDay(180)
),

orders as (
    select brand_id, customer_id, ordered_at, net_amount, gross_amount, discount_amount
    from {{ ref('orders') }}
    where status = 'completed' and customer_id is not null
),

history as (
    select
        s.brand_id as brand_id, s.as_of as as_of, s.is_current as is_current,
        assumeNotNull(o.customer_id) as customer_id,
        count()                                                                  as orders_total,
        sum(o.net_amount)                                                        as net_total,
        min(o.ordered_at)                                                        as first_order_at,
        max(o.ordered_at)                                                        as last_order_at,
        countIf(o.ordered_at >= s.as_of - toIntervalDay(90))                     as orders_90d,
        countIf(o.ordered_at >= s.as_of - toIntervalDay(180)
                and o.ordered_at < s.as_of - toIntervalDay(90))                  as orders_prev_90d,
        countIf(o.ordered_at >= s.as_of - toIntervalDay(365))                    as orders_365d,
        sumIf(o.net_amount, o.ordered_at >= s.as_of - toIntervalDay(365))        as net_365d,
        sumIf(o.gross_amount, o.ordered_at >= s.as_of - toIntervalDay(365))      as gross_365d,
        sumIf(o.discount_amount, o.ordered_at >= s.as_of - toIntervalDay(365))   as discount_365d,
        sumIf(o.discount_amount, o.ordered_at >= s.as_of - toIntervalDay(90))    as discount_90d
    from snapshots s
    inner join orders o on o.brand_id = s.brand_id
    where o.ordered_at < s.as_of
    group by s.brand_id, s.as_of, s.is_current, o.customer_id
),

refunds as (
    select s.brand_id as brand_id, s.as_of as as_of, assumeNotNull(r.customer_id) as customer_id,
           sum(r.amount) as refunds_365d
    from snapshots s
    inner join {{ ref('refunds') }} r on r.brand_id = s.brand_id
    where r.customer_id is not null
      and r.refunded_at < s.as_of and r.refunded_at >= s.as_of - toIntervalDay(365)
    group by s.brand_id, s.as_of, r.customer_id
)

select
    h.*,
    dateDiff('day', h.last_order_at, h.as_of)                                       as recency_days,
    dateDiff('day', h.first_order_at, h.as_of)                                      as tenure_days,
    if(h.orders_total > 1,
       dateDiff('day', h.first_order_at, h.last_order_at) / (h.orders_total - 1),
       null)                                                                        as avg_gap_days,
    if(h.gross_365d > 0, toFloat64(h.discount_365d) / toFloat64(h.gross_365d), null) as discount_share_365d,
    ifNull(r.refunds_365d, toDecimal128(0, 4))                                      as refunds_365d
from history h
left join refunds r on r.brand_id = h.brand_id and r.as_of = h.as_of and r.customer_id = h.customer_id
