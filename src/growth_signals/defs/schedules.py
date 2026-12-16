"""One job that refreshes every asset, daily at 06:00 Istanbul time."""

import dagster as dg

daily_refresh = dg.define_asset_job("daily_refresh", selection=dg.AssetSelection.all())

defs = dg.Definitions(
    jobs=[daily_refresh],
    schedules=[
        dg.ScheduleDefinition(
            job=daily_refresh, cron_schedule="0 6 * * *", execution_timezone="Europe/Istanbul"
        )
    ],
)
