"""ClickHouse connection, as a Dagster resource and as a plain helper for scripts and tests."""

import os

import clickhouse_connect
import dagster as dg


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


class ClickHouseResource(dg.ConfigurableResource):
    """Connection settings for the ClickHouse server in docker-compose.yml.

    Assets ask for it by parameter name, e.g. `def my_asset(clickhouse: ClickHouseResource)`.
    """

    host: str = "localhost"
    port: int = 8123
    username: str = "signals"
    password: str = "signals"

    def client(self, database: str = "default"):
        return clickhouse_connect.get_client(
            host=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            database=database,
        )

    @classmethod
    def from_env(cls) -> "ClickHouseResource":
        return cls(
            host=_env("CLICKHOUSE_HOST", "localhost"),
            port=int(_env("CLICKHOUSE_PORT", "8123")),
            username=_env("CLICKHOUSE_USER", "signals"),
            password=_env("CLICKHOUSE_PASSWORD", "signals"),
        )


def get_client(database: str = "default"):
    """Same connection outside Dagster (scripts, tests)."""
    return ClickHouseResource.from_env().client(database)
