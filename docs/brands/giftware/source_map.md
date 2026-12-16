# giftware: source map

Source: UCI Online Retail II, one Excel workbook exported from the wholesaler's ERP.
Raw table: `raw_giftware.invoice_lines`. Mapping: `transform/models/staging/giftware/`.

| Source | Canonical | Rule |
|---|---|---|
| `Invoice` not starting with C or A | `orders.order_id` | One invoice is one order. Status is always `completed`. |
| `Invoice` starting with C | `refunds.refund_id` | Credit note. `refunds.order_id` is null: the source does not link it to the invoice it cancels. |
| `Invoice` starting with A | quarantine `bad_debt_adjustment` | Accounting entry, not a sale. |
| `StockCode` | `order_lines.product_id`, `line_type` | POST, DOT, C2, C3 are shipping. D is discount. BANK CHARGES, AMAZONFEE, CRUK are fees. M, m, S, B, ADJUST* are adjustments. TEST* are tests. gift_* and GIFT are gift cards. Everything else is a product. |
| `Description` | `products.name` | The most recent non-empty name for the code. |
| `Quantity` | `order_lines.quantity` | Negative quantity on a normal invoice is a stock movement, not a sale: quarantined. |
| `InvoiceDate` | `orders.ordered_at` | Excel serial number, London wall-clock time, converted to UTC. |
| `Price` | `order_lines.unit_price` | Float text such as `2.5499999999999998`, rounded to 4 places through a string. |
| `Customer ID` | `orders.customer_id` | Kept as text (`13085`, never `13085.0`). Empty means a guest order: customer_id is null. |
| `Country` | `customers.country` | The country on the customer's latest invoice. |

Held back from canonical, with a reason, in `canonical.quarantine`:

| Reason | Rows | Why |
|---|---|---|
| sheet_overlap | 22,523 | The second sheet repeats 1-9 December 2010. |
| exact_duplicate | 11,812 | Identical in every column inside one sheet (12,133 in total; the rest are already counted as overlap). |
| stock_movement_not_a_sale | 3,393 | Negative quantity on a normal invoice, no customer: damaged or lost stock. |
| bad_debt_adjustment | 6 | Invoices starting with A. |
| refund_with_positive_quantity | 1 | A credit note that adds goods. |
