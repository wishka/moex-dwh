import datetime as dt

from ingestion import moex
from ingestion.__main__ import load_universe
from ingestion.sinks import RAW_TABLES, ddl, to_rows


def _page(rows, index, total, pagesize=2):
    return {
        "history": {"columns": moex.CANDLE_COLUMNS, "data": rows},
        "history.cursor": {"columns": ["INDEX", "TOTAL", "PAGESIZE"], "data": [[index, total, pagesize]]},
    }


def test_table_rows_lowercases_columns():
    payload = {"dividends": {"columns": ["secid", "VALUE"], "data": [["SBER", 34.84]]}}
    assert moex.table_rows(payload, "dividends") == [{"secid": "SBER", "value": 34.84}]


def test_table_rows_missing_block():
    assert moex.table_rows({}, "history") == []


def test_iter_candles_follows_cursor():
    pages = {
        0: _page([["SBER", "TQBR", "2026-01-05", 1, 2, 3, 0.5, 10, 5]] * 2, 0, 3),
        2: _page([["SBER", "TQBR", "2026-01-07", 1, 2, 3, 0.5, 10, 5]], 2, 3),
    }
    seen = []

    def fake(url):
        start = int(url.split("start=")[1].split("&")[0])
        seen.append(start)
        return pages[start]

    rows = list(moex.iter_candles("SBER", dt.date(2026, 1, 1), fetcher=fake))
    assert seen == [0, 2]
    assert len(rows) == 3
    assert rows[-1]["tradedate"] == "2026-01-07"
    assert set(rows[0]) == {c.lower() for c in moex.CANDLE_COLUMNS}


def test_fetch_securities_filters_universe():
    payload = {"securities": {"columns": moex.SECURITY_COLUMNS, "data": [
        ["SBER", "TQBR", "Сбербанк", "Сбербанк ПАО", "RU0009029540", 10, "1", 1],
        ["XXXX", "TQBR", "Другая", "Другая", "RU000", 1, "1", 3],
    ]}}
    rows = moex.fetch_securities(["SBER"], fetcher=lambda url: payload)
    assert [r["secid"] for r in rows] == ["SBER"]


def test_universe_seed_is_valid():
    secids = load_universe()
    assert len(secids) == len(set(secids)) >= 10
    assert all(s.isupper() and s.isalpha() for s in secids)


def test_raw_rows_match_ddl():
    loaded_at = dt.datetime(2026, 1, 1)
    rows = to_rows("moex_dividends", [{"secid": "SBER", "value": 1.0, "extra": "x"}], loaded_at)
    assert len(rows[0]) == len(RAW_TABLES["moex_dividends"]) + 1
    assert rows[0][-1] == loaded_at
    assert ddl("moex_candles").startswith("create table if not exists raw.moex_candles (")
