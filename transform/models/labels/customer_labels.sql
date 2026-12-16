{{ config(order_by='(brand_id, customer_id)') }}
{#
  One row per customer per brand, scored as of today. churn_probability is the calibrated rate for the
  customer's band, taken from label_calibration.
#}
select
    s.brand_id                         as brand_id,
    s.customer_id                      as customer_id,
    s.as_of                            as scored_at,
    s.churn_band                       as churn_risk,
    c.observed_rate                    as churn_probability,
    s.high_ltv_potential               as high_ltv_potential,
    s.discount_sensitivity             as discount_sensitivity,
    round(s.churn_score, 2)            as churn_score,
    round(s.expected_gap_days, 1)      as expected_gap_days,
    round(s.value_score_180d, 2)       as value_score_180d
from {{ ref('label_scores') }} s
left join {{ ref('label_calibration') }} c
    on c.brand_id = s.brand_id and c.label = 'churn_risk' and c.band = s.churn_band
where s.is_current
