{{ config(order_by='(brand_id, label, band)') }}
{#
  Calibration: for each brand, label and band, what happened next in past snapshots.
  churn_risk: the share of customers in the band with no order in the next 90 days.
  high_ltv_potential: the band's share of revenue in the next 180 days.
  If every band has about the same rate, the label carries no information for that brand.
#}
with joined as (
    select s.brand_id as brand_id, s.churn_band as churn_band, s.high_ltv_potential as high_ltv_potential,
           o.purchased_next_90d as purchased_next_90d, o.net_next_180d as net_next_180d,
           o.horizon_90d_complete as h90, o.horizon_180d_complete as h180
    from {{ ref('label_scores') }} s
    inner join {{ ref('customer_outcomes') }} o
        on o.brand_id = s.brand_id and o.customer_id = s.customer_id and o.as_of = s.as_of
    where not s.is_current
),
churn as (
    select brand_id, 'churn_risk' as label, churn_band as band, count() as customer_snapshots,
           round(1 - avg(purchased_next_90d), 4) as observed_rate,
           'share with no order in the next 90 days' as observed_metric
    from joined where h90
    group by brand_id, churn_band
),
ltv_totals as (
    select brand_id, sum(net_next_180d) as total from joined where h180 group by brand_id
),
ltv as (
    select j.brand_id as brand_id, 'high_ltv_potential' as label,
           if(j.high_ltv_potential, 'top_10pct', 'rest') as band, count() as customer_snapshots,
           round(toFloat64(sum(j.net_next_180d)) / toFloat64(any(t.total)), 4) as observed_rate,
           'share of next-180-day revenue' as observed_metric
    from joined j inner join ltv_totals t on t.brand_id = j.brand_id
    where j.h180
    group by j.brand_id, band
)
select * from churn
union all
select * from ltv
