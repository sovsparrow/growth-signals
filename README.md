# growth-signals

[![ci](https://github.com/sovsparrow/growth-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/sovsparrow/growth-signals/actions/workflows/ci.yml)

Customer labels and detections on real retail data, end to end.

Three public datasets from three very different stores go through one pipeline: raw data
in, one canonical schema in the middle, per-customer signals out. The signals are labels
(churn risk, high LTV potential, discount sensitivity) and detections (early churn signals,
unnecessary discounting, value leakage). Everything above the canonical schema is the same
code for every store.

Dagster orchestrates, ClickHouse stores, dbt transforms, Cube serves the metrics. Python and SQL. The whole pipeline
runs from an empty database in under a minute on a laptop.

## Why three stores

Each store's data has a different shape and different problems. The repo uses three
sources that differ in format, keys, dates and discounts, and checks that the same label
and detection code gives sensible results on all of them.

| Brand id | Dataset | What it is | Shape of the data |
|---|---|---|---|
| `giftware` | [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) | UK online gift wholesaler, Dec 2009 to Dec 2011 | One Excel export, two sheets, 1.07M invoice lines |
| `grocery` | [dunnhumby The Complete Journey](https://www.kaggle.com/datasets/frtgnn/dunnhumby-the-complete-journey) | 2,500 loyalty-card households over 102 weeks | CSV dump: 2.6M transaction lines, three kinds of discount, campaigns |
| `marketplace` | [Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) | Brazilian online marketplace, 2016 to 2018 | Relational tables, 99k orders |

Problems found in each source:

- **giftware**: no customer id on 23% of lines (guest orders). Cancellations are separate
  credit-note invoices that do not say what they cancel. The two sheets overlap by nine
  days. Dates are Excel serial numbers and prices are float text (`2.5499999999999998`).
  Postage, fees, manual adjustments and test products sit in the same column as goods.
- **grocery**: no calendar dates, only day numbers. Three kinds of discount, all negative.
- **marketplace**: a new customer id on every order. 99,441 order ids are 96,096 people,
  and almost nobody orders twice.

## What comes out

The full results, regenerated on every run: **[docs/results.md](docs/results.md)**.

Labels, scored today for every customer (`signals.customer_labels`):

| Label | How it is scored |
|---|---|
| `churn_risk` | Days since last order divided by the customer's usual gap between orders. Low below 1, medium from 1, high from 2. |
| `churn_probability` | The observed churn rate of the customer's band in past snapshots (calibration). |
| `high_ltv_potential` | Top 10% of the brand by expected spend over the next 180 days. |
| `discount_sensitivity` | Tercile of the share of spend given back as discount. Null for brands without discount data. |

Calibration (`signals.label_calibration`) checks every label against what happened next,
using past snapshots where the outcome is known. Real output:

| Brand | No order in next 90 days: low risk | medium | high | Top 10% LTV share of next-180-day revenue |
|---|---|---|---|---|
| giftware | 46% | 54% | 76% | 58% |
| grocery | 3% | 6% | 25% | 32% |
| marketplace | 98% | 99% | 99% | 22% |

The churn label separates customers on giftware and grocery. On marketplace it carries no
information, because almost nobody orders twice. The calibration table shows this without
any brand-specific code.

Detections, raised today (`signals.detections`), each with the money at stake and the
evidence in words:

| Detection | Fires when |
|---|---|
| `early_churn_signal` | A top-20% customer is past their usual gap and ordered less in the last 90 days than in the 90 before. |
| `unnecessary_discounting` | A customer in the lowest discount-sensitivity third still got discounts in the last 90 days. Needs discount data, so it never fires on giftware. |
| `value_leakage` | Refunds are at least 20% of what the customer spent in the last year and in the brand's top quarter by refund value. |

Audiences (`signals.audience_members`) turn labels and detections into lists to send to a
CRM, each with a stable 10% holdout. `signals.audience_summary` gives the minimum
detectable lift for each one, so you know before sending whether a test can prove anything.

## Architecture

```mermaid
flowchart LR
    subgraph sources[Brand sources]
        A[giftware<br/>Excel export]
        B[grocery<br/>CSV dump]
        C[marketplace<br/>tables]
    end
    subgraph platform[Dagster]
        R[raw_*<br/>as delivered]
        S[staging<br/>typed, quarantined, mapped]
        K[canonical<br/>one schema, all brands]
        F[features<br/>point in time]
        L[signals<br/>labels, calibration, detections]
        X[activation<br/>audiences with holdout]
    end
    A --> R
    B --> R
    C --> R
    R --> S --> K --> F --> L --> X
    L --> P[report<br/>docs/results.md]
    K --> C[Cube<br/>semantic layer]
    L --> C
    C --> D[dashboards, agents]
```

The same graph in Dagster after a full run. Each box is a group of assets; the green number
is how many assets in it are materialized:

![Dagster asset lineage](docs/img/dagster_lineage.png)

One ClickHouse database per layer:

| Database | Built by | Contents |
|---|---|---|
| `raw_<brand>` | Python assets (DuckDB reads, ClickHouse stores) | Source data as delivered, values as text, plus file, sheet, row and load id |
| `staging` | dbt | Typed source tables, quarantine flags, and one `<brand>__<table>` mapping per canonical table |
| `canonical` | dbt | `customers`, `orders`, `order_lines`, `refunds`, `products`, `quarantine` for every brand. Contract: [`contracts/canonical_v1.yml`](contracts/canonical_v1.yml) |
| `features` | dbt | One row per customer per as-of date, every 30 days, using only orders before that date; outcomes after it in a separate table |
| `signals` | dbt | Scores, calibration, labels, detections, audiences |
| `platform` | dbt seed | Brand settings: currency, timezone, source, license |

## Semantic layer

Cube sits on top of `canonical` and `signals` and defines every metric once: net revenue,
discount rate, average order value, buyers, expected churners, money at stake. Dashboards
and agents query Cube instead of writing SQL, so they cannot each invent their own
definition of revenue. Each measure carries a description written for whoever reads it,
person or agent; for example, revenue is in the brand's currency and must not be added
across brands.

The `growth` view joins orders to the buyer's labels and the brand's currency:

```json
{"measures": ["growth.net_revenue", "growth.buyers"],
 "dimensions": ["growth.brand_id", "growth.customers_churn_risk", "growth.brands_currency"]}
```

`tests/semantic` asks Cube and ClickHouse the same questions and checks that the answers
match, including that the join to labels does not duplicate orders. Models are in
`semantic/model/`.

Every dbt model is a Dagster asset and every dbt test is an asset check. Raw assets have
blocking checks, so a bad load stops before staging. A `daily_refresh` job runs everything
at 06:00.

## Quickstart

Needs Docker and [uv](https://docs.astral.sh/uv/).

```bash
make setup    # Python deps, dbt parse
make up       # ClickHouse
make data     # download the three datasets (about 300 MB) and verify their checksums
make doctor   # everything should say ok
make dev      # Dagster UI on http://localhost:3000, then materialize all
make semantic # Cube playground on http://localhost:4000
```

Or without the UI: `make run`. Then `make test`.

## Layout

```
contracts/       canonical schema contract
docs/            results report, per-brand discovery report and source map
scripts/         download and doctor
src/growth_signals/
  defs/          what Dagster loads: raw assets, dbt assets, report, schedule, resources
  lib/           ClickHouse resource, raw landing, report builder, Cube client, paths
semantic/        Cube model: cubes and the growth view
transform/       dbt project
  models/staging/<brand>/   one folder per brand: typing, quarantine, mapping
  models/canonical/         the union into the contract, one line per table
  models/features|labels|detections|activation/
tests/
  contract/      every canonical table against the contract
  data/          discovery report, raw landing, pipeline invariants
  semantic/      Cube answers match ClickHouse
```

Adding a brand: land its files in raw, write `<brand>__<table>` models in
`transform/models/staging/<brand>/`, add it to `vars.brands` in `dbt_project.yml`. The
contract tests tell you when it fits. Nothing above canonical changes.

## Not built yet

- Marketplace from a live Postgres with a read-only role and incremental loads, instead of
  CSV files.
- A warehouse-native target (Snowflake or BigQuery) next to ClickHouse.
- Uplift models for the audiences. The scores here are deterministic rules on purpose: easy
  to explain and calibrate first.

## Docs

- [giftware discovery report](docs/brands/giftware/discovery.yml) and
  [source map](docs/brands/giftware/source_map.md).

## Data and licenses

Code: MIT. The datasets are not in the repo; `make data` downloads them from the original
sources and records a SHA-256 for each file.

- **UCI Online Retail II**: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine
  Learning Repository. https://doi.org/10.24432/C5CG6D. CC BY 4.0.
- **dunnhumby The Complete Journey**: dunnhumby, via Kaggle. Open Database License 1.0
  (database) and Database Contents License 1.0 (contents).
- **Olist Brazilian E-Commerce Public Dataset**: Olist, via Kaggle. CC BY-NC-SA 4.0, so
  non-commercial use only.
