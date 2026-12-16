"""The giftware export landed in raw as delivered: every row, text values, load metadata."""

import pytest

from tests.conftest import not_built, table_exists

TABLE = "raw_giftware.invoice_lines"
SOURCE_COLUMNS = [
    "Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country",
]
METADATA_COLUMNS = ["_source_file", "_source_sheet", "_source_row", "_load_id", "_loaded_at"]


@pytest.fixture(scope="module")
def columns(ch):
    if not table_exists(ch, "raw_giftware", "invoice_lines"):
        not_built(f"{TABLE} does not exist. Materialize raw_giftware/invoice_lines in Dagster.")
    rows = ch.query(
        "SELECT name, type FROM system.columns WHERE database = 'raw_giftware' AND table = 'invoice_lines'"
    ).result_rows
    return dict(rows)


def test_source_columns_kept_with_source_names(columns):
    missing = [c for c in SOURCE_COLUMNS if c not in columns]
    assert not missing, f"Raw keeps the source's column names exactly. Missing: {missing}"


def test_source_columns_are_text(columns):
    not_text = {c: t for c, t in columns.items() if c in SOURCE_COLUMNS and "String" not in t}
    assert not not_text, f"Raw stores values as delivered text; typing happens in staging: {not_text}"


def test_metadata_columns(columns):
    missing = [c for c in METADATA_COLUMNS if c not in columns]
    assert not missing, f"Missing load metadata columns: {missing}"


def test_every_row_landed(ch, columns, giftware_truth):
    landed = ch.query(f"SELECT count() FROM {TABLE}").result_rows[0][0]
    assert landed == len(giftware_truth), "Raw has every row of every sheet, duplicates included."


def test_rows_per_sheet(ch, columns, giftware_truth):
    landed = dict(ch.query(f"SELECT _source_sheet, count() FROM {TABLE} GROUP BY 1").result_rows)
    assert landed == giftware_truth.groupby("sheet").size().to_dict()


def test_source_row_identifies_a_row(ch, columns):
    dupes = ch.query(
        f"SELECT count() FROM (SELECT _source_sheet, _source_row FROM {TABLE} GROUP BY 1, 2 HAVING count() > 1)"
    ).result_rows[0][0]
    assert dupes == 0, "(_source_sheet, _source_row) must point at exactly one row of the file."


def test_one_load_only(ch, columns):
    loads = ch.query(f"SELECT uniqExact(_load_id) FROM {TABLE}").result_rows[0][0]
    assert loads == 1, (
        "Full refresh means the table holds exactly one load. If you see more, a rerun "
        "appended instead of replacing."
    )


def test_ids_not_mangled(ch, columns):
    bad = ch.query(
        f"SELECT count() FROM {TABLE} WHERE `Customer ID` LIKE '%.0' OR Invoice LIKE '%.0'"
    ).result_rows[0][0]
    assert bad == 0, "Ids like '13085.0' mean a number went through a float. Read ids as text."


def test_empty_cells_are_null_not_text(ch, columns, giftware_truth):
    nulls = ch.query(f"SELECT countIf(`Customer ID` IS NULL) FROM {TABLE}").result_rows[0][0]
    assert nulls == int(giftware_truth["Customer ID"].isna().sum()), (
        "Empty cells should land as NULL, not as 'nan', 'None' or ''."
    )
