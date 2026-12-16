"""Every canonical table must match contracts/canonical_v1.yml.

Tables that do not exist yet are skipped. Once a table exists, it must match exactly:
the right columns, the right ClickHouse types, a unique primary key, and only the
accepted values where the contract lists them.
"""

import pytest

from tests.conftest import REPO_ROOT, load_yaml, table_exists

CONTRACT = load_yaml(REPO_ROOT / "contracts" / "canonical_v1.yml")
TYPES = {
    "string": "String",
    "timestamp": "DateTime64(3, 'UTC')",
    "integer": "Int64",
    "money": "Decimal(18, 4)",
    "boolean": "Bool",
}


def expected_type(spec: dict) -> str:
    base = TYPES[spec["type"]]
    return f"Nullable({base})" if spec.get("nullable") else base


@pytest.fixture(params=sorted(CONTRACT["tables"]))
def table(request, ch):
    name = request.param
    if not table_exists(ch, "canonical", name):
        pytest.skip(f"canonical.{name} not built yet")
    return name, CONTRACT["tables"][name]


def test_columns_and_types(ch, table):
    name, spec = table
    actual = dict(
        ch.query(
            "SELECT name, type FROM system.columns WHERE database = 'canonical' AND table = {t:String}",
            parameters={"t": name},
        ).result_rows
    )
    expected = {col: expected_type(s) for col, s in spec["columns"].items()}
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    wrong = {c: (actual[c], t) for c, t in expected.items() if c in actual and actual[c] != t}
    assert not missing, f"canonical.{name} is missing columns: {missing}"
    assert not extra, f"canonical.{name} has columns the contract does not define: {extra}"
    assert not wrong, f"canonical.{name} wrong types (actual, expected): {wrong}"


def test_primary_key_unique(ch, table):
    name, spec = table
    key = ", ".join(spec["primary_key"])
    dupes = ch.query(
        f"SELECT count() FROM (SELECT {key} FROM canonical.{name} GROUP BY {key} HAVING count() > 1)"
    ).result_rows[0][0]
    assert dupes == 0, f"canonical.{name}: {dupes} duplicated keys on ({key})"


def test_accepted_values(ch, table):
    name, spec = table
    for col, s in spec["columns"].items():
        allowed = s.get("accepted_values")
        if not allowed:
            continue
        seen = {r[0] for r in ch.query(f"SELECT DISTINCT {col} FROM canonical.{name}").result_rows}
        assert seen <= set(allowed), f"canonical.{name}.{col} has values outside {allowed}: {seen - set(allowed)}"


def test_every_brand_is_known(ch, table):
    name, _ = table
    unknown = ch.query(
        f"SELECT DISTINCT brand_id FROM canonical.{name} WHERE brand_id NOT IN (SELECT brand_id FROM platform.brands)"
    ).result_rows
    assert not unknown, f"canonical.{name} has brand_ids missing from platform.brands: {unknown}"
