{{ config(order_by='(brand_id, as_of, customer_id)') }}
{#
  Deterministic scores for every customer at every as_of. Same inputs, same score, every
  run: no sampling, no training step. The code is identical for every brand; only the
  brand's own distribution (median gap, percentiles) changes the cut-offs.

  churn_score         days since last order / the customer's usual gap between orders.
                      1.0 means "due now", 2.0 means "twice as late as usual". One-time
                      buyers use the brand's median gap.
  value_score_180d    half of the last year's spend, discounted by how overdue they are.
  discount_share      share of the last year's shelf-price spend given back as discount.
                      Only for brands where at least 2% of orders carry a discount.
#}
with f as (
    select * from {{ ref('customer_features') }}
),
brand as (
    select brand_id, as_of,
           quantileExactIf(0.5)(avg_gap_days, orders_total > 1) as median_gap_days
    from f group by brand_id, as_of
),
coverage as (
    select brand_id, countIf(discount_amount > 0) / count() as discount_coverage
    from {{ ref('orders') }} where status = 'completed' group by brand_id
),
scored as (
    select
        f.brand_id as brand_id, f.customer_id as customer_id, f.as_of as as_of, f.is_current as is_current,
        greatest(coalesce(f.avg_gap_days, b.median_gap_days, 30), 7)                as expected_gap_days,
        f.recency_days / expected_gap_days                                          as churn_score,
        multiIf(churn_score >= 2, 'high', churn_score >= 1, 'medium', 'low')        as churn_band,
        toFloat64(f.net_365d) / 2 / (1 + greatest(churn_score - 1, 0))              as value_score_180d,
        if(c.discount_coverage >= 0.02, f.discount_share_365d, null)                as discount_share
    from f
    inner join brand b on b.brand_id = f.brand_id and b.as_of = f.as_of
    inner join coverage c on c.brand_id = f.brand_id
),
ranked as (
    select
        *,
        row_number() over (partition by brand_id, as_of order by value_score_180d desc)
            / count() over (partition by brand_id, as_of)                           as value_rank_pct
    from scored
),
discount_ranked as (
    select brand_id, as_of, customer_id,
           -- rank, not row_number: customers with the same share (often 0) share a band.
           (rank() over (partition by brand_id, as_of order by discount_share) - 1)
               / count() over (partition by brand_id, as_of)                        as discount_pct
    from scored
    where discount_share is not null
)
select
    r.*,
    r.value_rank_pct <= 0.10                                                        as high_ltv_potential,
    multiIf(d.discount_pct is null, null,
            d.discount_pct > 2 / 3, 'high',
            d.discount_pct > 1 / 3, 'medium',
            'low')                                                                  as discount_sensitivity
from ranked r
left join discount_ranked d
    on d.brand_id = r.brand_id and d.as_of = r.as_of and d.customer_id = r.customer_id
