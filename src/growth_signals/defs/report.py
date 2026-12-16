"""The last step of the pipeline: write the results report for people to read.

The report goes to docs/results.md, so the latest results are readable on GitHub, and into
the asset's metadata, so it is readable in the Dagster UI on the asset's page.
"""

import dagster as dg

from growth_signals.lib.clickhouse import ClickHouseResource
from growth_signals.lib.paths import REPO_ROOT
from growth_signals.lib.report import build

REPORT_PATH = REPO_ROOT / "docs" / "results.md"


@dg.asset(
    key=["report", "results"],
    group_name="report",
    kinds={"markdown"},
    deps=[
        ["canonical", "orders"],
        ["canonical", "quarantine"],
        ["signals", "customer_labels"],
        ["signals", "label_calibration"],
        ["signals", "detections"],
        ["signals", "audience_summary"],
    ],
    description="Results report: brands, labels, calibration, detections, audiences, quarantine.",
)
def results(clickhouse: ClickHouseResource) -> dg.MaterializeResult:
    text = build(clickhouse.client())
    REPORT_PATH.write_text(text + "\n")
    return dg.MaterializeResult(
        metadata={
            "path": str(REPORT_PATH.relative_to(REPO_ROOT)),
            "report": dg.MetadataValue.md(text),
        }
    )
