"""The platform runs: ClickHouse is up, the data is downloaded, the brands seed is loaded."""

from tests.conftest import table_exists


def test_clickhouse_is_up(ch):
    assert ch.query("SELECT 1").result_rows[0][0] == 1


def test_all_three_brands_downloaded(manifest):
    assert set(manifest) >= {"giftware", "grocery", "marketplace"}


def test_brands_seed_materialized(ch):
    assert table_exists(ch, "platform", "brands"), (
        "platform.brands is missing. In the Dagster UI, materialize platform/brands."
    )
    rows = ch.query("SELECT brand_id FROM platform.brands ORDER BY brand_id").result_rows
    assert [r[0] for r in rows] == ["giftware", "grocery", "marketplace"]
