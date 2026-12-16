"""End-to-end checks on what the pipeline produced. Run after the daily_refresh job."""

import pytest

from tests.conftest import not_built, table_exists

BRANDS = {"giftware", "grocery", "marketplace"}


@pytest.fixture(scope="module")
def built(ch):
    for db, table in [("canonical", "orders"), ("signals", "customer_labels"), ("signals", "detections")]:
        if not table_exists(ch, db, table):
            not_built(f"{db}.{table} is missing. Run the daily_refresh job in Dagster.")
    return ch


def scalar(ch, sql):
    return ch.query(sql).result_rows[0][0]


def test_every_brand_reaches_canonical(built):
    brands = {r[0] for r in built.query("SELECT DISTINCT brand_id FROM canonical.orders").result_rows}
    assert brands == BRANDS


def test_raw_rows_are_accounted_for(built):
    """Giftware: every raw row is either a canonical line, a refund line, or quarantined."""
    raw = scalar(built, "SELECT count() FROM raw_giftware.invoice_lines")
    typed = scalar(built, "SELECT count() FROM staging.stg_giftware__invoice_lines")
    assert raw == typed, "staging must keep every raw row; quarantine marks, it does not drop"
    kept = scalar(
        built,
        "SELECT countIf(quarantine_reason IS NULL) FROM staging.stg_giftware__invoice_lines",
    )
    held = scalar(built, "SELECT count() FROM canonical.quarantine WHERE brand_id = 'giftware'")
    assert kept + held == raw


def test_marketplace_identity_resolution(built):
    """Olist gives every order a new customer_id. Canonical counts people, not order ids."""
    people = scalar(built, "SELECT count() FROM canonical.customers WHERE brand_id = 'marketplace'")
    order_ids = scalar(built, "SELECT count() FROM raw_marketplace.customers")
    assert people < order_ids
    guests = scalar(
        built, "SELECT countIf(customer_id IS NULL) FROM canonical.orders WHERE brand_id = 'marketplace'"
    )
    assert guests == 0


def test_no_feature_reads_the_future(built):
    leaks = scalar(built, "SELECT count() FROM features.customer_features WHERE last_order_at >= as_of")
    assert leaks == 0


def test_every_customer_is_labelled_once(built):
    dupes = scalar(
        built,
        """SELECT count() FROM (SELECT brand_id, customer_id FROM signals.customer_labels
           GROUP BY 1, 2 HAVING count() > 1)""",
    )
    assert dupes == 0


def test_churn_label_ranks_where_customers_repeat(built):
    """Calibration: on brands with repeat buyers, high risk must churn more than low risk."""
    rows = {
        (b, band): rate
        for b, band, rate in built.query(
            """SELECT brand_id, band, observed_rate FROM signals.label_calibration
               WHERE label = 'churn_risk'"""
        ).result_rows
    }
    for brand in ("giftware", "grocery"):
        assert rows[(brand, "high")] > rows[(brand, "low")], brand


def test_discount_detection_needs_discount_data(built):
    """unnecessary_discounting uses discount_sensitivity, which is null without discount data."""
    raised = scalar(
        built,
        """SELECT count() FROM signals.detections
           WHERE brand_id = 'giftware' AND detection = 'unnecessary_discounting'""",
    )
    assert raised == 0


def test_holdout_is_about_ten_percent(built):
    share = scalar(built, "SELECT avg(is_holdout) FROM signals.audience_members")
    assert 0.07 < share < 0.13
