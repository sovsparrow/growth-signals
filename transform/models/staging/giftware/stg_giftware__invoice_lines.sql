{{ config(materialized='table', order_by='(_source_sheet, _source_row)') }}
{#
  Typed invoice lines, one per raw row, with a quarantine_reason when the row must not
  reach canonical. Nothing is dropped here: giftware__quarantine counts what is held back.
#}
with typed as (
    select
        Invoice                                         as invoice,
        StockCode                                       as stock_code,
        nullIf(trim(Description), '')                   as description,
        toInt64(toFloat64(Quantity))                    as quantity,
        {{ money('Price') }}                            as unit_price,
        {{ excel_serial_to_utc('InvoiceDate', 'Europe/London') }} as invoiced_at,
        `Customer ID`                                   as customer_id,
        Country                                         as country,
        _source_sheet,
        _source_row,
        toString(_source_row)                           as line_id,
        toFloat64(InvoiceDate)                          as invoice_serial
    from {{ source('raw_giftware', 'invoice_lines') }}
),

flagged as (
    select
        *,
        multiIf(
            stock_code in ('POST', 'DOT', 'C2', 'C3'),                       'shipping',
            stock_code = 'D',                                                'discount',
            stock_code in ('BANK CHARGES', 'AMAZONFEE', 'CRUK'),             'fee',
            stock_code in ('M', 'm', 'S', 'B', 'ADJUST', 'ADJUST2'),         'adjustment',
            stock_code in ('TEST001', 'TEST002'),                            'test',
            stock_code = 'GIFT' or startsWith(stock_code, 'gift_0001_'),     'gift_card',
            'product'
        ) as line_type,
        multiIf(startsWith(invoice, 'C'), 'refund', startsWith(invoice, 'A'), 'bad_debt', 'order') as document_type,
        -- The two sheets overlap: the later sheet repeats the first days of December 2010.
        invoice_serial <= max(if(_source_sheet = 'Year 2009-2010', invoice_serial, null)) over ()
            and _source_sheet = 'Year 2010-2011'                             as in_sheet_overlap,
        row_number() over (
            partition by _source_sheet, invoice, stock_code, description, quantity, unit_price,
                         invoiced_at, customer_id, country
            order by _source_row
        ) > 1                                                                as is_exact_duplicate
    from typed
)

select
    * except (invoice_serial),
    multiIf(
        in_sheet_overlap,                                    'sheet_overlap',
        is_exact_duplicate,                                  'exact_duplicate',
        document_type = 'bad_debt',                          'bad_debt_adjustment',
        document_type = 'order' and quantity <= 0,           'stock_movement_not_a_sale',
        document_type = 'refund' and quantity > 0,           'refund_with_positive_quantity',
        null
    ) as quarantine_reason
from flagged
