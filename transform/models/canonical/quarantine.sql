{{ config(order_by='(brand_id, reason)') }}
-- Every row held back from canonical, across brands. Nothing is dropped silently.
select * from {{ ref('giftware__quarantine') }}
union all
select * from {{ ref('grocery__quarantine') }}
