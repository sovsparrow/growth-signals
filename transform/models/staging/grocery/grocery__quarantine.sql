select 'grocery' as brand_id, assumeNotNull(quarantine_reason) as reason, '' as _source_sheet, _source_row, basket_id as invoice, product_id as stock_code
from {{ ref('stg_grocery__transactions') }}
where quarantine_reason is not null
