"""Shared resources. Assets get them by parameter name: `clickhouse`, `dbt`."""

import dagster as dg
from dagster_dbt import DbtCliResource

from growth_signals.lib.clickhouse import ClickHouseResource
from growth_signals.lib.dbt import dbt_project


@dg.definitions
def resources() -> dg.Definitions:
    return dg.Definitions(
        resources={
            "clickhouse": ClickHouseResource.from_env(),
            "dbt": DbtCliResource(project_dir=dbt_project),
        }
    )
