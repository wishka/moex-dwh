"""Приёмники слоя RAW: DuckDB (локально и в CI) и Snowflake (прод).

Оба создают одинаковые таблицы в схеме RAW, пишут только append и добавляют _loaded_at.
Дедупликация — в staging-моделях dbt, так загрузка остаётся идемпотентной и простой.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
from typing import Protocol

log = logging.getLogger(__name__)

RAW_TABLES: dict[str, dict[str, str]] = {
    "moex_candles": {
        "secid": "varchar", "boardid": "varchar", "tradedate": "date",
        "open": "double", "close": "double", "high": "double", "low": "double",
        "value": "double", "volume": "double",
    },
    "moex_securities": {
        "secid": "varchar", "boardid": "varchar", "shortname": "varchar", "secname": "varchar",
        "isin": "varchar", "lotsize": "integer", "sectype": "varchar", "listlevel": "integer",
    },
    "moex_dividends": {
        "secid": "varchar", "isin": "varchar", "registryclosedate": "date",
        "value": "double", "currencyid": "varchar",
    },
    "news_articles": {
        "guid": "varchar", "source": "varchar", "title": "varchar", "link": "varchar",
        "summary": "varchar", "published_at": "timestamp",
    },
}


def ddl(table: str) -> str:
    cols = ", ".join(f"{c} {t}" for c, t in RAW_TABLES[table].items())
    return f"create table if not exists raw.{table} ({cols}, _loaded_at timestamp)"


def to_rows(table: str, records: list[dict], loaded_at: dt.datetime) -> list[tuple]:
    cols = list(RAW_TABLES[table])
    return [tuple(r.get(c) for c in cols) + (loaded_at,) for r in records]


class Sink(Protocol):
    def prepare(self) -> None: ...
    def insert(self, table: str, records: list[dict]) -> int: ...
    def max_dates(self, table: str, key: str, date_col: str) -> dict[str, dt.date]: ...
    def close(self) -> None: ...


class _SqlSink:
    placeholder = "?"

    def __init__(self) -> None:
        self.conn = None
        self.loaded_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)

    def _cursor(self):
        return self.conn.cursor()

    def prepare(self) -> None:
        cur = self._cursor()
        cur.execute("create schema if not exists raw")
        for table in RAW_TABLES:
            cur.execute(ddl(table))

    def insert(self, table: str, records: list[dict]) -> int:
        if not records:
            return 0
        cols = list(RAW_TABLES[table]) + ["_loaded_at"]
        marks = ", ".join([self.placeholder] * len(cols))
        sql = f"insert into raw.{table} ({', '.join(cols)}) values ({marks})"
        rows = to_rows(table, records, self.loaded_at)
        self._cursor().executemany(sql, rows)
        log.info("raw.%s: +%s rows", table, len(rows))
        return len(rows)

    def max_dates(self, table: str, key: str, date_col: str) -> dict[str, dt.date]:
        cur = self._cursor()
        cur.execute(f"select {key}, max({date_col}) from raw.{table} group by 1")
        return {k: d for k, d in cur.fetchall() if d is not None}

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()


class DuckDBSink(_SqlSink):
    def __init__(self, path: str | None = None) -> None:
        super().__init__()
        import duckdb  # импорт здесь, чтобы тесты не требовали драйверов

        self.path = path or os.environ.get("DUCKDB_PATH", "warehouse/moex.duckdb")
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self.conn = duckdb.connect(self.path)


class SnowflakeSink(_SqlSink):
    placeholder = "%s"

    def __init__(self) -> None:
        super().__init__()
        import snowflake.connector

        self.conn = snowflake.connector.connect(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ.get("SNOWFLAKE_PASSWORD"),
            private_key_file=os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH"),
            role=os.environ.get("SNOWFLAKE_ROLE", "TRANSFORMER"),
            warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_XS"),
            database=os.environ.get("SNOWFLAKE_DATABASE", "MOEX_DWH"),
            client_session_keep_alive=False,
        )

    def insert(self, table: str, records: list[dict]) -> int:
        # Snowflake быстрее принимает пачки по несколько тысяч строк
        total = 0
        for i in range(0, len(records), 5000):
            total += super().insert(table, records[i : i + 5000])
        return total


def make_sink(kind: str) -> Sink:
    if kind == "duckdb":
        return DuckDBSink()
    if kind == "snowflake":
        return SnowflakeSink()
    raise ValueError(f"unknown sink: {kind}")
