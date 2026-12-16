.PHONY: setup up down reset data doctor dev semantic run sql test lint

setup:            ## install Python deps into .venv
	uv sync
	uv run dbt parse --project-dir transform --profiles-dir transform --quiet

up:               ## start ClickHouse and wait until it is healthy
	docker compose up -d --wait clickhouse

down:             ## stop containers, keep data
	docker compose down

reset:            ## stop containers and delete the ClickHouse volume
	docker compose down -v

data:             ## download the three datasets into data/landing
	uv run python scripts/download_data.py

doctor:           ## check that everything is in place
	uv run python scripts/doctor.py

dev:              ## Dagster UI on http://localhost:3000, run history kept in .dagster_home
	mkdir -p .dagster_home && touch .dagster_home/dagster.yaml && DAGSTER_HOME=$(CURDIR)/.dagster_home uv run dg dev

semantic:         ## Cube semantic layer on http://localhost:4000
	docker compose --profile semantic up -d cube

run:              ## run the whole pipeline once, without the UI
	mkdir -p .dagster_home && touch .dagster_home/dagster.yaml && DAGSTER_HOME=$(CURDIR)/.dagster_home uv run dg launch --job daily_refresh

sql:              ## ClickHouse shell
	docker compose exec clickhouse clickhouse-client -u $${CLICKHOUSE_USER:-signals} --password $${CLICKHOUSE_PASSWORD:-signals}

test:             ## all tests
	uv run pytest

lint:
	uv run ruff check src scripts tests
