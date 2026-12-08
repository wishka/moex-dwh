"""Клиент MOEX ISS: дневные свечи, справочник бумаг, дивиденды.

Документация API: https://iss.moex.com/iss/reference/
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Iterator

from .http import fetch_json

ISS = "https://iss.moex.com/iss"
BOARD = "TQBR"  # основной режим торгов акциями

CANDLE_COLUMNS = ["SECID", "BOARDID", "TRADEDATE", "OPEN", "CLOSE", "HIGH", "LOW", "VALUE", "VOLUME"]
SECURITY_COLUMNS = ["SECID", "BOARDID", "SHORTNAME", "SECNAME", "ISIN", "LOTSIZE", "SECTYPE", "LISTLEVEL"]

Fetcher = Callable[[str], dict]


def table_rows(payload: dict, block: str) -> list[dict]:
    """Превращает блок ISS {"columns": [...], "data": [[...]]} в список словарей с ключами в нижнем регистре."""
    part = payload.get(block) or {}
    cols = [c.lower() for c in part.get("columns", [])]
    return [dict(zip(cols, row, strict=False)) for row in part.get("data", [])]


def _cursor(payload: dict, block: str) -> tuple[int, int, int] | None:
    rows = table_rows(payload, f"{block}.cursor")
    if not rows:
        return None
    c = rows[0]
    return int(c["index"]), int(c["total"]), int(c["pagesize"])


def iter_candles(
    secid: str, date_from: dt.date, date_till: dt.date | None = None, fetcher: Fetcher = fetch_json
) -> Iterator[dict]:
    """Дневная история торгов по бумаге с постраничной загрузкой (ISS отдаёт по 100 строк)."""
    start = 0
    till = f"&till={date_till.isoformat()}" if date_till else ""
    while True:
        url = (
            f"{ISS}/history/engines/stock/markets/shares/boards/{BOARD}/securities/{secid}.json"
            f"?from={date_from.isoformat()}{till}&start={start}&iss.meta=off"
            f"&history.columns={','.join(CANDLE_COLUMNS)}"
        )
        payload = fetcher(url)
        rows = table_rows(payload, "history")
        yield from rows
        cur = _cursor(payload, "history")
        if cur is None:
            if not rows:
                return
            start += len(rows)  # курсора нет — листаем, пока не придёт пустая страница
            continue
        index, total, pagesize = cur
        start = index + pagesize
        if start >= total:
            return


def fetch_securities(secids: list[str], fetcher: Fetcher = fetch_json) -> list[dict]:
    """Справочник бумаг режима TQBR, отфильтрованный по нашему списку."""
    url = (
        f"{ISS}/engines/stock/markets/shares/boards/{BOARD}/securities.json"
        f"?iss.meta=off&iss.only=securities&securities.columns={','.join(SECURITY_COLUMNS)}"
    )
    wanted = set(secids)
    return [r for r in table_rows(fetcher(url), "securities") if r["secid"] in wanted]


def fetch_dividends(secid: str, fetcher: Fetcher = fetch_json) -> list[dict]:
    url = f"{ISS}/securities/{secid}/dividends.json?iss.meta=off"
    return table_rows(fetcher(url), "dividends")
