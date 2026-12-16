"""The dbt project in transform/, as Dagster sees it."""

from dagster_dbt import DbtProject

from growth_signals.lib.paths import TRANSFORM_DIR

dbt_project = DbtProject(project_dir=TRANSFORM_DIR, profiles_dir=TRANSFORM_DIR)

# Under `dg dev` this runs `dbt parse` so the manifest is always fresh.
# Elsewhere (tests, CI) run `make setup`, which parses once.
dbt_project.prepare_if_dev()
