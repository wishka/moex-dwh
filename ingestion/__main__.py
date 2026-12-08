"""CLI загрузки.

    python -m ingestion --sink duckdb               # всё: бумаги, свечи, дивиденды, новости
    python -m ingestion --sink snowflake --only candles --days 30
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import logging
import os
import pathlib
import sys

from . import moex, news
from .sinks import make_sink

log = logging.getLogger("ingestion")
UNIVERSE = pathlib.Path(__file__).resolve().parents[1] / "dbt" / "seeds" / "securities_universe.csv"
STEPS = ("securities", "candles", "dividends", "news")


def load_universe(path: pathlib.Path = UNIVERSE) -> list[str]:
    """Список бумаг берём из dbt-сида: один источник правды для загрузки и моделей."""
    with path.open(encoding="utf-8") as f:
        return [row["secid"] for row in csv.DictReader(f)]


def run(sink_kind: str, steps: tuple[str, ...], days: int, feeds: dict[str, str]) -> dict:
    secids = load_universe()
    today = dt.date.today()
    sink = make_sink(sink_kind)
    stats: dict[str, int] = {}
    errors: list[str] = []
    try:
        sink.prepare()

        if "securities" in steps:
            stats["moex_securities"] = sink.insert("moex_securities", moex.fetch_securities(secids))

        if "candles" in steps:
            # Инкремент: догружаем с последней даты минус 3 дня (поправки биржи), иначе — полная глубина
            last = sink.max_dates("moex_candles", "secid", "tradedate")
            rows = []
            for secid in secids:
                since = last.get(secid)
                date_from = since - dt.timedelta(days=3) if since else today - dt.timedelta(days=days)
                try:
                    rows.extend(moex.iter_candles(secid, date_from))
                except Exception as exc:  # одна бумага не должна валить всю загрузку
                    errors.append(f"candles {secid}: {exc}")
            stats["moex_candles"] = sink.insert("moex_candles", rows)

        if "dividends" in steps:
            rows = []
            for secid in secids:
                try:
                    rows.extend(moex.fetch_dividends(secid))
                except Exception as exc:
                    errors.append(f"dividends {secid}: {exc}")
            stats["moex_dividends"] = sink.insert("moex_dividends", rows)

        if "news" in steps:
            rows = []
            for source, url in feeds.items():
                try:
                    rows.extend(news.fetch_feed(source, url))
                except Exception as exc:
                    errors.append(f"news {source}: {exc}")
            stats["news_articles"] = sink.insert("news_articles", rows)
    finally:
        sink.close()

    for e in errors:
        log.error(e)
    return {"loaded": stats, "errors": errors}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ingestion", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sink", choices=["duckdb", "snowflake"], default=os.environ.get("SINK", "duckdb"))
    p.add_argument("--only", nargs="+", choices=STEPS, default=list(STEPS))
    p.add_argument("--days", type=int, default=400, help="глубина первой загрузки свечей")
    p.add_argument("--feeds", help='JSON {"source": "url"}; по умолчанию Интерфакс и РБК')
    p.add_argument("--max-errors", type=int, default=5, help="сколько ошибок источников терпим до падения")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    feeds = json.loads(args.feeds or os.environ.get("NEWS_FEEDS") or "null") or news.DEFAULT_FEEDS

    result = run(args.sink, tuple(args.only), args.days, feeds)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not any(result["loaded"].values()):
        log.error("nothing loaded")
        return 1
    return 1 if len(result["errors"]) > args.max_errors else 0


if __name__ == "__main__":
    sys.exit(main())
