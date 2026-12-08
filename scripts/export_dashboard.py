"""Выгружает витрины в компактные JSON для дашборда на сайте.

    python scripts/export_dashboard.py --out site/data

Читает из той же цели, что и dbt (DBT_TARGET=duckdb|snowflake), и добавляет итоги
последнего `dbt build` из dbt/target/run_results.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import decimal
import json
import os
import pathlib
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN_RESULTS = ROOT / "dbt" / "target" / "run_results.json"


def connect(target: str):
    if target == "snowflake":
        import snowflake.connector

        conn = snowflake.connector.connect(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            password=os.environ.get("SNOWFLAKE_PASSWORD"),
            role=os.environ.get("SNOWFLAKE_ROLE", "TRANSFORMER"),
            warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_XS"),
            database=os.environ.get("SNOWFLAKE_DATABASE", "MOEX_DWH"),
        )
    else:
        import duckdb

        conn = duckdb.connect(os.environ.get("DUCKDB_PATH", str(ROOT / "warehouse" / "moex.duckdb")), read_only=True)
    return conn


def query(conn, sql: str) -> list[dict]:
    cur = conn.cursor()
    cur.execute(sql)
    cols = [d[0].lower() for d in cur.description]
    return [dict(zip(cols, row, strict=False)) for row in cur.fetchall()]


def clean(value):
    """Типы драйверов → JSON: даты в ISO, Decimal во float, округление до 6 знаков."""
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        value = float(value)
    if isinstance(value, float):
        return None if value != value else round(value, 6)  # NaN → null
    return value


def cleaned(rows: list[dict]) -> list[dict]:
    return [{k: clean(v) for k, v in r.items()} for r in rows]


def test_summary(path: pathlib.Path = RUN_RESULTS) -> dict:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    tests = [r for r in data.get("results", []) if r.get("unique_id", "").startswith("test.")]
    models = [r for r in data.get("results", []) if r.get("unique_id", "").startswith(("model.", "snapshot.", "seed."))]
    return {
        "tests": dict(Counter(r["status"] for r in tests)),
        "nodes": dict(Counter(r["status"] for r in models)),
        "elapsed_sec": round(data.get("elapsed_time", 0), 1),
        "dbt_version": data.get("metadata", {}).get("dbt_version"),
    }


def build(conn) -> dict[str, object]:
    overview = cleaned(query(conn, "select * from marts.mart_security_overview order by secid"))

    prices: dict[str, list] = defaultdict(list)
    for r in query(conn, """
        select secid, trade_date, close_price
        from marts.fct_daily_prices
        where trade_date > (select max(trade_date) from marts.fct_daily_prices) - interval '400 days'
        order by secid, trade_date
    """):
        prices[r["secid"]].append([clean(r["trade_date"]), clean(r["close_price"])])

    market = cleaned(query(conn, """
        select trade_date, equal_weight_index, avg_return, advancers, decliners, turnover_rub
        from marts.mart_market_daily
        order by trade_date
    """))

    mentions = query(conn, """
        select article_id, secid, news_source, title, link, published_at
        from marts.fct_news_mentions
        order by published_at desc
    """)
    articles: dict[str, dict] = {}
    for r in mentions:
        a = articles.setdefault(r["article_id"], {
            "title": r["title"], "link": r["link"], "source": r["news_source"],
            "published_at": clean(r["published_at"]), "secids": [],
        })
        a["secids"].append(r["secid"])
    news_latest = list(articles.values())[:40]

    news_daily = cleaned(query(conn, """
        select published_date, sum(articles) as articles, sum(articles_with_mentions) as with_mentions
        from marts.mart_news_daily
        group by published_date
        order by published_date
    """))[-30:]

    counts = query(conn, """
        select 'fct_daily_prices' as model, count(*) as row_count from marts.fct_daily_prices
        union all select 'fct_dividends', count(*) from marts.fct_dividends
        union all select 'fct_news_mentions', count(*) from marts.fct_news_mentions
        union all select 'dim_security', count(*) from marts.dim_security
    """)

    meta = {
        "built_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "warehouse": os.environ.get("DBT_TARGET", "duckdb"),
        "commit": os.environ.get("GITHUB_SHA", "")[:7],
        "last_trade_date": max((o["last_date"] for o in overview if o.get("last_date")), default=None),
        "row_counts": {r["model"]: int(r["row_count"]) for r in counts},
        "dbt": test_summary(),
    }
    return {
        "meta": meta,
        "overview": overview,
        "prices": prices,
        "market": market,
        "news": {"latest": news_latest, "daily": news_daily},
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default=str(ROOT / "site" / "data"))
    args = p.parse_args()

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    conn = connect(os.environ.get("DBT_TARGET", "duckdb"))
    try:
        payload = build(conn)
    finally:
        conn.close()
    for name, data in payload.items():
        (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"wrote {out / name}.json")


if __name__ == "__main__":
    main()
