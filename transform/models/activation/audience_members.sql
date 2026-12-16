{{ config(order_by='(brand_id, audience, customer_id)') }}
{#
  Audiences built from labels and detections, ready to send to a CRM or ad platform.
  Every audience keeps a 10% holdout that gets no action. The split is a hash of
  brand, customer and audience: stable across runs, so a customer never flips group.
  Comparing members to holdout later is how we know the action worked.
#}
with members as (
    select brand_id, customer_id, 'win_back_high_value' as audience, scored_at as built_at
    from {{ ref('customer_labels') }}
    where high_ltv_potential and churn_risk in ('medium', 'high')

    union all

    select brand_id, customer_id, 'stop_discounting_full_price_buyers', detected_at
    from {{ ref('detections') }}
    where detection = 'unnecessary_discounting'
)
select *, cityHash64(brand_id, customer_id, audience) % 10 = 0 as is_holdout
from members
