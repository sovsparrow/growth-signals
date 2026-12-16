"""The semantic layer gives the same numbers as the warehouse.

Each test asks Cube a question and asks ClickHouse the same question directly. If a measure
definition drifts (a missing filter, a wrong join that duplicates rows), the totals stop
matching. Skipped when Cube is not running: `make semantic`.
"""

import urllib.error

import pytest

from growth_signals.lib.cube import load


@pytest.fixture(scope="module")
def cube():
    try:
        load({"measures": ["customers.count"]}, timeout=10)
    except (urllib.error.URLError, ConnectionError, RuntimeError, TimeoutError):
        pytest.skip("Cube is not running: make semantic")
    return load


def by_brand(rows, brand_field, measure):
    return {r[brand_field]: float(r[measure]) for r in rows}


def test_net_revenue_matches_warehouse(cube, ch):
    rows = cube({"measures": ["orders.net_revenue"], "dimensions": ["orders.brand_id"]})
    warehouse = dict(
        ch.query(
            """SELECT brand_id, toFloat64(sum(net_amount)) FROM canonical.orders
               WHERE status = 'completed' GROUP BY brand_id"""
        ).result_rows
    )
    got = by_brand(rows, "orders.brand_id", "orders.net_revenue")
    assert got.keys() == warehouse.keys()
    for brand, value in warehouse.items():
        assert got[brand] == pytest.approx(value, rel=1e-9), brand


def test_view_join_does_not_duplicate_orders(cube, ch):
    """Joining orders to customer labels must not change the order count (fan-out check)."""
    rows = cube({"measures": ["growth.completed_orders"], "dimensions": ["growth.brand_id"]})
    warehouse = dict(
        ch.query(
            "SELECT brand_id, count() FROM canonical.orders WHERE status = 'completed' GROUP BY brand_id"
        ).result_rows
    )
    assert by_brand(rows, "growth.brand_id", "growth.completed_orders") == {k: float(v) for k, v in warehouse.items()}


def test_customer_counts_match_labels(cube, ch):
    rows = cube({"measures": ["customers.count"], "dimensions": ["customers.brand_id", "customers.churn_risk"]})
    got = {(r["customers.brand_id"], r["customers.churn_risk"]): int(r["customers.count"]) for r in rows}
    warehouse = {
        (b, c): n
        for b, c, n in ch.query(
            "SELECT brand_id, churn_risk, count() FROM signals.customer_labels GROUP BY 1, 2"
        ).result_rows
    }
    assert got == warehouse


def test_every_money_measure_has_a_currency(cube):
    rows = cube({"measures": ["growth.net_revenue"], "dimensions": ["growth.brand_id", "growth.brands_currency"]})
    assert all(r["growth.brands_currency"] for r in rows)
