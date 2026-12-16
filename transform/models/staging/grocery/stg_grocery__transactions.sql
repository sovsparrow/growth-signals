{{ config(materialized='table', order_by='_source_row') }}
{#
  The source has no dates, only DAY 1..711 and TRANS_TIME as HHMM. Day 1 is pinned to
  var('grocery_day_one') so dates are readable. Recency, gaps and windows do not depend
  on the anchor. Store timezone is unknown, so times are treated as UTC.

  Discounts are negative in the source. Here they are positive amounts:
    retail_discount        loyalty-card markdown
    coupon_discount        manufacturer coupon
    coupon_match_discount  retailer matching a manufacturer coupon
  gross = what the basket line would cost at shelf price (sales value + markdowns).
#}
with typed as (
    select
        household_key                                         as customer_id,
        BASKET_ID                                             as basket_id,
        toString(_source_row)                                 as line_id,
        PRODUCT_ID                                            as product_id,
        STORE_ID                                              as store_id,
        toInt64(DAY)                                          as day_number,
        toInt64(WEEK_NO)                                      as week_number,
        toInt64(toFloat64(QUANTITY))                          as quantity,
        {{ money('SALES_VALUE') }}                            as sales_value,
        abs({{ money('RETAIL_DISC') }})                       as retail_discount,
        abs({{ money('COUPON_DISC') }})                       as coupon_discount,
        abs({{ money('COUPON_MATCH_DISC') }})                 as coupon_match_discount,
        toTimeZone(
            toDateTime64('{{ var("grocery_day_one") }} 00:00:00', 3, 'UTC')
              + toIntervalDay(toInt64(DAY) - 1)
              + toIntervalMinute(intDiv(toInt64(TRANS_TIME), 100) * 60 + toInt64(TRANS_TIME) % 100),
            'UTC')                                            as purchased_at,
        _source_row
    from {{ source('raw_grocery', 'transactions') }}
)

select
    *,
    sales_value + retail_discount + coupon_match_discount             as gross_amount,
    retail_discount + coupon_discount + coupon_match_discount         as discount_amount,
    if(quantity = 0 and sales_value = 0, 'empty_line', null)          as quarantine_reason
from typed
