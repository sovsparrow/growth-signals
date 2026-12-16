"""Raw landing for the three brands.

  giftware     one Excel workbook, two sheets (an ERP export)
  grocery      CSV files (a loyalty-card data dump)
  marketplace  CSV files (tables of an operational database)
"""

import dagster as dg
import openpyxl

from growth_signals.lib.clickhouse import ClickHouseResource
from growth_signals.lib.paths import LANDING_DIR
from growth_signals.lib.raw import Part, land, raw_checks

GROCERY_FILES = {
    "transactions": "transaction_data.csv",
    "households": "hh_demographic.csv",
    "products": "product.csv",
    "campaigns": "campaign_desc.csv",
    "campaign_households": "campaign_table.csv",
    "coupons": "coupon.csv",
    "coupon_redemptions": "coupon_redempt.csv",
}
MARKETPLACE_FILES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}


def _csv(path) -> Part:
    return Part(f"read_csv('{path}', all_varchar=true, header=true)", path.name)


def _raw_asset(brand: str, table: str, parts_fn, description: str):
    database = f"raw_{brand}"

    @dg.asset(
        key=[database, table],
        group_name="ingest",
        kinds={"duckdb", "clickhouse"},
        description=description,
        tags={"brand": brand, "layer": "raw"},
        check_specs=[
            dg.AssetCheckSpec(name, asset=[database, table], blocking=True)
            for name in ("not_empty", "single_load", "row_address_unique")
        ],
    )
    def _asset(context: dg.AssetExecutionContext, clickhouse: ClickHouseResource):
        client = clickhouse.client()
        result = land(client, database, table, parts_fn())
        context.log.info(f"{database}.{table}: {result['rows']} rows, load {result['load_id']}")
        yield dg.MaterializeResult(
            metadata={
                "rows": result["rows"],
                "rows_per_part": dg.MetadataValue.json(result["rows_per_part"]),
                "source_columns": dg.MetadataValue.json(result["columns"]),
                "load_id": result["load_id"],
            }
        )
        for name, passed, detail in raw_checks(client, database, table):
            yield dg.AssetCheckResult(check_name=name, passed=passed, description=detail)

    _asset.__name__ = f"raw_{brand}__{table}"
    return _asset


def _giftware_parts():
    path = LANDING_DIR / "giftware" / "online_retail_II.xlsx"
    sheets = openpyxl.load_workbook(path, read_only=True).sheetnames
    # all_varchar: without it DuckDB guesses Invoice is a number and fails on 'C489449'.
    return [Part(f"read_xlsx('{path}', sheet='{s}', all_varchar=true)", path.name, s) for s in sheets]


assets = [
    _raw_asset(
        "giftware",
        "invoice_lines",
        _giftware_parts,
        "UCI Online Retail II: the gift wholesaler's ERP export, both sheets, as delivered.",
    ),
    *[
        _raw_asset(
            "grocery",
            table,
            lambda f=file: [_csv(LANDING_DIR / "grocery" / f)],
            f"dunnhumby The Complete Journey: {file}, as delivered.",
        )
        for table, file in GROCERY_FILES.items()
    ],
    *[
        _raw_asset(
            "marketplace",
            table,
            lambda f=file: [_csv(LANDING_DIR / "marketplace" / f)],
            f"Olist: {file}, as delivered.",
        )
        for table, file in MARKETPLACE_FILES.items()
    ],
]

defs = dg.Definitions(assets=assets)
