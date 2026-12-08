export DBT_TARGET ?= duckdb
export DUCKDB_PATH ?= $(CURDIR)/warehouse/moex.duckdb
export DBT_PROFILES_DIR ?= $(CURDIR)/dbt

.PHONY: install ingest build docs export test lint all serve clean

install:            ## зависимости (для Snowflake: pip install -r requirements-snowflake.txt)
	pip install -r requirements.txt -r requirements-dev.txt

ingest:             ## MOEX ISS + RSS → raw
	python -m ingestion --sink $(DBT_TARGET)

build:              ## seeds, snapshot, модели и тесты
	cd dbt && dbt deps && dbt build

export:             ## витрины → site/data/*.json
	python scripts/export_dashboard.py --out site/data

docs:               ## dbt docs одним файлом → site/docs
	cd dbt && dbt docs generate --static && mkdir -p ../site/docs && cp target/static_index.html ../site/docs/index.html

all: ingest build export docs

test:
	pytest -q ingestion

lint:
	ruff check ingestion scripts airflow

serve:              ## http://localhost:8000 — дашборд-данные и документация
	python -m http.server 8000 -d site

clean:
	rm -rf warehouse dbt/target dbt/dbt_packages dbt/logs site/data site/docs
