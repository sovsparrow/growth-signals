{{ config(order_by='(brand_id, detection, customer_id)') }}
{#
  Detections raised as of today, one row per customer and detection, with the money at
  stake and the evidence as text. A label describes a customer; a detection points at
  a customer someone should look at now.

  early_churn_signal       a valuable customer is slipping: past their usual gap, and
                           ordering less than in the 90 days before. Not lost yet.
  unnecessary_discounting  a customer who mostly pays full price (discount_sensitivity =
                           low) still got discounts in the last 90 days. Margin handed to
                           someone who would have paid anyway. Needs the
                           discount_sensitivity label, so brands without discount data
                           never raise it.
  value_leakage            refunds and credit notes eat a large share of what the customer
                           spends.
#}
with cur as (
    select l.*, f.orders_90d, f.orders_prev_90d, f.recency_days, f.net_365d, f.discount_90d,
           f.discount_share_365d, f.refunds_365d
    from {{ ref('customer_labels') }} l
    inner join {{ ref('customer_features') }} f
        on f.brand_id = l.brand_id and f.customer_id = l.customer_id and f.as_of = l.scored_at
),
cuts as (
    select brand_id,
           quantileExactIf(0.8)(net_365d, net_365d > 0)        as top20_spend,
           quantileExactIf(0.75)(refunds_365d, refunds_365d > 0) as p75_refunds
    from cur group by brand_id
)

select
    c.brand_id as brand_id, c.customer_id as customer_id, 'early_churn_signal' as detection,
    c.scored_at as detected_at,
    toDecimal128(c.net_365d, 4) as amount_at_stake,
    format('{} days since last order, usually every {} days. {} orders in the last 90 days, {} in the 90 before. Spent {} in the last year.',
           toString(c.recency_days), toString(round(c.expected_gap_days)), toString(c.orders_90d),
           toString(c.orders_prev_90d), toString(round(c.net_365d))) as evidence
from cur c inner join cuts k on k.brand_id = c.brand_id
where c.churn_risk = 'medium' and c.net_365d >= k.top20_spend and c.orders_90d < c.orders_prev_90d

union all

select
    c.brand_id, c.customer_id, 'unnecessary_discounting', c.scored_at,
    toDecimal128(c.discount_90d, 4),
    format('Discount share of spend over the last year: {}%, in the lowest third of the brand. Still got {} of discount in the last 90 days.',
           toString(round(c.discount_share_365d * 100, 1)), toString(round(c.discount_90d, 2)))
from cur c
where c.discount_sensitivity = 'low' and c.discount_90d > 0

union all

select
    c.brand_id, c.customer_id, 'value_leakage', c.scored_at,
    toDecimal128(c.refunds_365d, 4),
    format('Refunds of {} against {} net spend in the last year ({}%).',
           toString(round(c.refunds_365d)), toString(round(c.net_365d)),
           toString(round(100 * toFloat64(c.refunds_365d) / nullIf(toFloat64(c.net_365d + c.refunds_365d), 0))))
from cur c inner join cuts k on k.brand_id = c.brand_id
where c.refunds_365d > 0 and c.refunds_365d >= k.p75_refunds
  and toFloat64(c.refunds_365d) / nullIf(toFloat64(c.net_365d + c.refunds_365d), 0) >= 0.2
