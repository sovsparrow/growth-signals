-- Rows held back from canonical, with the reason. The count is checked, never hidden.
select 'giftware' as brand_id, assumeNotNull(quarantine_reason) as reason, _source_sheet, _source_row, invoice, stock_code
from {{ ref('stg_giftware__invoice_lines') }}
where quarantine_reason is not null
