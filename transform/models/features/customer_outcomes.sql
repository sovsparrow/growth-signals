{{ config(order_by='(brand_id, as_of, customer_id)') }}
{#
  What each customer did after each as_of. Used only to calibrate and evaluate labels,
  never as an input to a score. horizon_*_complete is false when the data ends before the
  window does; those rows are left out of calibration instead of being counted as churn.
#}
with bounds as (
    select brand_id, max(ordered_at) as last_at
    from {{ ref('orders') }} where status = 'completed' group by brand_id
),
orders as (
    select brand_id, customer_id, ordered_at, net_amount
    from {{ ref('orders') }} where status = 'completed' and customer_id is not null
)
select
    f.brand_id as brand_id, f.customer_id as customer_id, f.as_of as as_of,
    countIf(o.ordered_at >= f.as_of and o.ordered_at < f.as_of + toIntervalDay(90)) > 0 as purchased_next_90d,
    ifNull(sumIf(o.net_amount, o.ordered_at >= f.as_of and o.ordered_at < f.as_of + toIntervalDay(180)),
           toDecimal128(0, 4))                                                      as net_next_180d,
    any(f.as_of + toIntervalDay(90) <= b.last_at)                                   as horizon_90d_complete,
    any(f.as_of + toIntervalDay(180) <= b.last_at)                                  as horizon_180d_complete
from {{ ref('customer_features') }} f
inner join bounds b on b.brand_id = f.brand_id
left join orders o on o.brand_id = f.brand_id and o.customer_id = f.customer_id
group by f.brand_id, f.customer_id, f.as_of
