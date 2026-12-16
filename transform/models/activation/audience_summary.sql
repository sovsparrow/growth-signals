{{ config(order_by='(brand_id, audience)') }}
{#
  Size of each audience and the smallest lift a test could detect.

  baseline_rate is the share of members expected to order in the next 90 days, from the
  calibrated churn probability. min_detectable_lift_pp is the minimum detectable effect in
  percentage points at 80% power and 5% significance (two-sided):
      2.8 * sqrt(p * (1 - p) * (1 / n_treated + 1 / n_holdout))
  If the lift you hope for is smaller than this, the test cannot tell you it worked.
#}
select
    m.brand_id as brand_id,
    m.audience as audience,
    count()                                   as members,
    countIf(not m.is_holdout)                 as treated,
    countIf(m.is_holdout)                     as holdout,
    round(1 - avg(l.churn_probability), 4)    as baseline_rate,
    round(100 * 2.8 * sqrt(baseline_rate * (1 - baseline_rate) * (1 / treated + 1 / holdout)), 1)
                                              as min_detectable_lift_pp
from {{ ref('audience_members') }} m
inner join {{ ref('customer_labels') }} l on l.brand_id = m.brand_id and l.customer_id = m.customer_id
group by m.brand_id, m.audience
