"""Raw landing assets. One asset per source table, keyed raw_<brand>/<table>.

dbt sources in transform/models/staging/<brand>/_sources.yml use the same names, so Dagster
draws the edge from each raw asset to the staging models that read it.
"""
