select
    'grocery'                                       as brand_id,
    PRODUCT_ID                                      as product_id,
    nullIf(trim(SUB_COMMODITY_DESC), '')            as name,
    nullIf(trim(DEPARTMENT), '')                    as category
from {{ source('raw_grocery', 'products') }}
