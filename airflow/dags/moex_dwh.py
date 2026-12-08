"""DAG для локального Airflow: тот же пайплайн, что и в GitHub Actions.

ingest_moex ─┐
             ├─> dbt_deps ─> dbt_snapshot_and_build ─> export_dashboard ─> dbt_docs
ingest_news ─┘
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow.operators.bash import BashOperator

from airflow import DAG

PROJECT = os.environ.get("MOEX_DWH_HOME", "/opt/moex-dwh")
ENV = {
    "DBT_TARGET": os.environ.get("DBT_TARGET", "duckdb"),
    "DUCKDB_PATH": f"{PROJECT}/warehouse/moex.duckdb",
    "DBT_PROFILES_DIR": f"{PROJECT}/dbt",
    "PATH": os.environ.get("PATH", ""),
}

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="moex_dwh_daily",
    description="MOEX ISS + RSS → raw → dbt marts → dashboard JSON",
    start_date=datetime(2026, 1, 1),
    schedule="20 16 * * 1-5",  # 19:20 МСК
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["moex", "dbt"],
) as dag:
    ingest_moex = BashOperator(
        task_id="ingest_moex",
        bash_command=f"cd {PROJECT} && python -m ingestion --sink $DBT_TARGET --only securities candles dividends",
        env=ENV,
    )
    # DuckDB допускает одного писателя: в режиме duckdb новости грузятся после свечей
    ingest_news = BashOperator(
        task_id="ingest_news",
        bash_command=f"cd {PROJECT} && python -m ingestion --sink $DBT_TARGET --only news",
        env=ENV,
    )
    dbt_deps = BashOperator(task_id="dbt_deps", bash_command=f"cd {PROJECT}/dbt && dbt deps", env=ENV)
    dbt_build = BashOperator(task_id="dbt_build", bash_command=f"cd {PROJECT}/dbt && dbt build", env=ENV)
    export = BashOperator(
        task_id="export_dashboard",
        bash_command=f"cd {PROJECT} && python scripts/export_dashboard.py --out site/data",
        env=ENV,
    )
    docs = BashOperator(
        task_id="dbt_docs",
        bash_command=f"cd {PROJECT}/dbt && dbt docs generate --static && mkdir -p ../site/docs "
        "&& cp target/static_index.html ../site/docs/index.html",
        env=ENV,
    )

    if ENV["DBT_TARGET"] == "duckdb":
        ingest_moex >> ingest_news >> dbt_deps
    else:
        [ingest_moex, ingest_news] >> dbt_deps
    dbt_deps >> dbt_build >> export >> docs
