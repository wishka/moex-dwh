import datetime as dt

from ingestion import news

RSS = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Лента</title>
  <item>
    <title>Сбербанк &amp; ВТБ отчитались</title>
    <link>https://example.ru/news/1</link>
    <guid>1</guid>
    <description><![CDATA[<p>Чистая   прибыль <b>выросла</b></p>]]></description>
    <pubDate>Mon, 07 Dec 2026 15:30:00 +0300</pubDate>
  </item>
  <item>
    <title>Без guid</title>
    <link>https://example.ru/news/2</link>
  </item>
  <item>
    <title></title>
    <link>https://example.ru/news/3</link>
  </item>
</channel></rss>""".encode()


def test_parse_rss_items():
    items = news.parse_rss(RSS, "test")
    assert len(items) == 2  # пустой заголовок отброшен
    first = items[0]
    assert first["guid"] == "test:1"
    assert first["title"] == "Сбербанк & ВТБ отчитались"
    assert first["summary"] == "Чистая прибыль выросла"
    assert first["published_at"] == dt.datetime(2026, 12, 7, 12, 30)  # переведено в UTC


def test_guid_fallback_is_stable():
    a = news.parse_rss(RSS, "test")[1]["guid"]
    b = news.parse_rss(RSS, "test")[1]["guid"]
    assert a == b and a.startswith("test:")


def test_parse_date_variants():
    assert news.parse_date("2026-12-07T10:00:00Z") == dt.datetime(2026, 12, 7, 10, 0)
    assert news.parse_date("garbage") is None
    assert news.parse_date(None) is None
