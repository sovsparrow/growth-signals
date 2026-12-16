"""The giftware discovery report (docs/brands/giftware/discovery.yml) is true.

Each number in the report is recomputed from the source file with pandas, independently of
the pipeline. If the source changes or someone edits the report, this fails.
"""

import pandas as pd
import pytest

from tests.conftest import REPO_ROOT, load_yaml

ANSWERS = REPO_ROOT / "docs" / "brands" / "giftware" / "discovery.yml"

# Stock codes that are not goods: postage, fees, manual adjustments, vouchers, tests.
KNOWN_NON_PRODUCT = {
    "POST", "DOT", "C2", "C3", "M", "m", "D", "S", "B", "BANK CHARGES", "AMAZONFEE", "CRUK",
    "ADJUST", "ADJUST2", "TEST001", "TEST002", "GIFT",
    *(f"gift_0001_{n}" for n in range(10, 100, 10)),
}


@pytest.fixture(scope="module")
def answers():
    if not ANSWERS.exists():
        pytest.fail(f"{ANSWERS.relative_to(REPO_ROOT)} is missing")
    return load_yaml(ANSWERS)


@pytest.fixture(scope="module")
def df(giftware_truth):
    return giftware_truth


def given(answers, key):
    value = answers.get(key)
    if value in (None, [], ""):
        pytest.fail(f"{key}: missing from the report")
    return value


def overlap_days(df: pd.DataFrame) -> list:
    days = df.assign(day=df["InvoiceDate"].dt.date).groupby("sheet")["day"].apply(set)
    sheets = sorted(days.index)
    return sorted(days[sheets[0]] & days[sheets[1]])


def test_sheets(answers, df):
    assert set(given(answers, "sheets")) == set(df["sheet"].unique()), "List every sheet name exactly."


def test_rows_total(answers, df):
    assert given(answers, "rows_total") == len(df), "Every row of every sheet, nothing removed."


def test_overlap_window(answers, df):
    days = overlap_days(df)
    first, last = str(given(answers, "overlap_first_day")), str(given(answers, "overlap_last_day"))
    assert (first, last) == (str(days[0]), str(days[-1])), (
        "Calendar days (YYYY-MM-DD) that have rows in both sheets: the first and the last."
    )


def test_overlap_rows(answers, df):
    days = set(overlap_days(df))
    later = df[df["sheet"] == max(df["sheet"].unique())]
    expected = int(later["InvoiceDate"].dt.date.isin(days).sum())
    assert given(answers, "overlap_rows") == expected, (
        "Rows in the later sheet (Year 2010-2011) dated on the overlapping days."
    )


def test_duplicate_rows_within_sheet(answers, df):
    cols = [c for c in df.columns if c != "sheet"]
    expected = int(sum(g[cols].duplicated().sum() for _, g in df.groupby("sheet")))
    assert given(answers, "duplicate_rows_within_sheet") == expected, (
        "Inside one sheet, extra copies of a row identical in every column. "
        "A row that appears 3 times counts 2. Do not compare across sheets."
    )


def test_lines_without_customer(answers, df):
    assert given(answers, "lines_without_customer") == int(df["Customer ID"].isna().sum()), (
        "Rows where Customer ID is empty, across both sheets as delivered."
    )


def test_cancellation_invoices(answers, df):
    expected = int(df.loc[df["Invoice"].str.startswith("C"), "Invoice"].nunique())
    assert given(answers, "cancellation_invoices") == expected, (
        "Distinct invoice numbers that start with C."
    )


def test_other_invoice_prefixes(answers, df):
    letters = df["Invoice"].str[0]
    expected = set(letters[~letters.str.isdigit() & (letters != "C")].unique())
    assert set(given(answers, "other_invoice_prefixes")) == expected, (
        "Letters other than C that an invoice number can start with."
    )


def test_customers(answers, df):
    assert given(answers, "customers") == int(df["Customer ID"].nunique()), (
        "Distinct non-empty Customer ID values."
    )


def test_repeat_customer_share(answers, df):
    bought = df[~df["Invoice"].str.startswith("C") & df["Customer ID"].notna()]
    invoices = bought.groupby("Customer ID")["Invoice"].nunique()
    expected = round(float((invoices >= 2).mean()), 3)
    assert abs(float(given(answers, "repeat_customer_share")) - expected) <= 0.001, (
        "Among customers with at least one invoice that does not start with C, the share "
        "with two or more such invoices. A number between 0 and 1, 3 decimals."
    )


def test_codes_with_many_descriptions(answers, df):
    n = df.dropna(subset=["Description"]).groupby("StockCode")["Description"].nunique()
    assert given(answers, "codes_with_many_descriptions") == int((n > 1).sum()), (
        "Stock codes that appear with more than one distinct, non-empty Description."
    )


def test_non_product_codes(answers, df):
    listed = set(given(answers, "non_product_codes"))
    missing = listed - set(df["StockCode"].unique())
    assert not missing, f"Not stock codes in this file: {sorted(missing)}"
    wrong = listed - KNOWN_NON_PRODUCT
    assert not wrong, f"These look like real goods, check their descriptions: {sorted(wrong)}"
    assert len(listed) >= 8, f"Found {len(listed)}. There are at least 8 kinds; keep looking."
