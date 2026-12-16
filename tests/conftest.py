import json
import os
from pathlib import Path

import pandas as pd
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
LANDING = REPO_ROOT / "data" / "landing"
CACHE = REPO_ROOT / "data" / ".cache"


@pytest.fixture(scope="session")
def ch():
    """ClickHouse client. Skips the test if the server is not up."""
    from growth_signals.lib.clickhouse import get_client

    try:
        client = get_client()
        client.query("SELECT 1")
    except Exception:  # noqa: BLE001
        pytest.skip("ClickHouse is not running: make up")
    return client


@pytest.fixture(scope="session")
def manifest():
    path = LANDING / "MANIFEST.json"
    if not path.exists():
        pytest.skip("data not downloaded: make data")
    return json.loads(path.read_text())


@pytest.fixture(scope="session")
def giftware_xlsx():
    path = LANDING / "giftware" / "online_retail_II.xlsx"
    if not path.exists():
        pytest.skip("giftware not downloaded: make data giftware")
    return path


@pytest.fixture(scope="session")
def giftware_truth(giftware_xlsx) -> pd.DataFrame:
    """The giftware export read with pandas, independently of the pipeline, cached as parquet.

    Used only to check answers and loads. Typed the way pandas reads Excel, plus a
    `sheet` column.
    """
    cached = CACHE / "truth" / "giftware.parquet"
    if not cached.exists():
        frames = []
        for sheet in pd.ExcelFile(giftware_xlsx).sheet_names:
            df = pd.read_excel(giftware_xlsx, sheet_name=sheet, dtype={"Invoice": str, "StockCode": str})
            df["Description"] = df["Description"].map(lambda v: None if pd.isna(v) else str(v))
            df["sheet"] = sheet
            frames.append(df)
        cached.parent.mkdir(parents=True, exist_ok=True)
        pd.concat(frames, ignore_index=True).to_parquet(cached)
    return pd.read_parquet(cached)


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text()) or {}


def table_exists(ch, database: str, table: str) -> bool:
    return bool(
        ch.query(
            "SELECT count() FROM system.tables WHERE database = {d:String} AND name = {t:String}",
            parameters={"d": database, "t": table},
        ).result_rows[0][0]
    )


def not_built(message: str):
    """An expected table is missing. Fails under STRICT=1 (CI), skips otherwise."""
    if os.getenv("STRICT") == "1":
        pytest.fail(message)
    pytest.skip(message)
