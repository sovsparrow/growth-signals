{#
  Identity resolution. Olist issues a new customer_id for every order; customer_unique_id
  is the person. Canonical customer_id is the unique id. 99,441 order-level ids resolve
  to about 96k people. The mapping is kept here so any number can be traced back.
#}
-- Prefix every column with the table alias. In ClickHouse an alias is visible in the whole
-- SELECT, so `customer_unique_id as customer_id` would also change what a bare
-- `customer_id` means on the line above it.
select c.customer_id as source_customer_id, c.customer_unique_id as customer_id, c.customer_state as customer_state
from {{ source('raw_marketplace', 'customers') }} as c
