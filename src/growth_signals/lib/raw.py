"""Raw landing: put a source file into ClickHouse exactly as delivered, plus load metadata.

Rules every raw table follows:
  - Source column names are kept as they are. Every source value is Nullable(String).
    Typing is staging's job, so a bad value never stops a load.
  - Each row gets _source_file, _source_sheet, _source_row (1-based, header is row 1),
    _load_id and _loaded_at, so any number downstream can be traced back to a cell.
  - Full refresh with an atomic swap: the new load goes into <table>__new and is swapped in
    with EXCHANGE TABLES. Readers see the old table or the new one, never half a load.
"""

import uuid
from dataclasses import dataclass

import duckdb

METADATA = ["_source_file", "_source_sheet", "_source_row", "_load_id", "_loaded_at"]


@dataclass
class Part:
    """One readable piece of a source: a CSV file, or one sheet of a workbook."""

    read_sql: str  # a DuckDB table function, e.g. read_csv('...', all_varchar=true)
    source_file: str
    source_sheet: str = ""


def land(client, database: str, table: str, parts: list[Part]) -> dict:
    load_id = str(uuid.uuid4())
    selects = [
        f"""SELECT *, '{p.source_file}' AS _source_file, '{p.source_sheet}' AS _source_sheet,
                   CAST(row_number() OVER () + 1 AS UINTEGER) AS _source_row
            FROM {p.read_sql}"""
        for p in parts
    ]
    sql = f"""SELECT *, '{load_id}' AS _load_id, now() AS _loaded_at
              FROM ({' UNION ALL BY NAME '.join(selects)})"""
    data = duckdb.sql(sql).arrow().read_all()

    source_cols = [c for c in data.column_names if c not in METADATA]
    ddl = ", ".join(f"`{c}` Nullable(String)" for c in source_cols)
    new, target = f"{database}.`{table}__new`", f"{database}.`{table}`"
    client.command(f"CREATE DATABASE IF NOT EXISTS {database}")
    client.command(f"DROP TABLE IF EXISTS {new}")
    client.command(
        f"""CREATE TABLE {new} (
              {ddl},
              _source_file String, _source_sheet String, _source_row UInt32,
              _load_id String, _loaded_at DateTime64(3, 'UTC'))
            ENGINE = MergeTree ORDER BY (_source_file, _source_sheet, _source_row)"""
    )
    client.insert_arrow(f"{database}.{table}__new", data)
    client.command(f"CREATE TABLE IF NOT EXISTS {target} AS {new}")
    client.command(f"EXCHANGE TABLES {new} AND {target}")
    client.command(f"DROP TABLE {new}")

    per_part = client.query(
        f"SELECT _source_file, _source_sheet, count() FROM {target} GROUP BY 1, 2 ORDER BY 1, 2"
    ).result_rows
    return {
        "rows": sum(r[2] for r in per_part),
        "rows_per_part": {f"{f} {s}".strip(): n for f, s, n in per_part},
        "columns": source_cols,
        "load_id": load_id,
    }


def raw_checks(client, database: str, table: str) -> list[tuple[str, bool, str]]:
    """Checks every raw table must pass after a load."""
    t = f"{database}.`{table}`"
    rows, loads, dup_keys = client.query(
        f"""SELECT count(), uniqExact(_load_id),
                   count() - uniqExact(_source_file, _source_sheet, _source_row) FROM {t}"""
    ).result_rows[0]
    return [
        ("not_empty", rows > 0, f"{rows} rows"),
        ("single_load", loads == 1, f"{loads} load ids (full refresh keeps exactly one)"),
        ("row_address_unique", dup_keys == 0, f"{dup_keys} duplicated (file, sheet, row)"),
    ]
