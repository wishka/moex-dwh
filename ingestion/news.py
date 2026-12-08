"""Сбор новостей из RSS-лент. Только стандартная библиотека: ElementTree + email.utils."""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from .http import fetch

# Ленты можно менять без правки кода: --feeds в CLI или переменная NEWS_FEEDS
DEFAULT_FEEDS = {
    "interfax": "https://www.interfax.ru/rss.asp",
    "rbc": "https://rssexport.rbc.ru/rbcnews/news/30/full.rss",
}

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def clean_text(value: str | None, limit: int = 2000) -> str:
    """Убирает HTML-теги и сущности, схлопывает пробелы."""
    if not value:
        return ""
    text = html.unescape(_TAG.sub(" ", value))
    return _WS.sub(" ", text).strip()[:limit]


def parse_date(value: str | None) -> dt.datetime | None:
    """RFC 822 (RSS) или ISO 8601 (Atom) → naive UTC."""
    if not value:
        return None
    value = value.strip()
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return parsed


def parse_rss(xml_bytes: bytes, source: str) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        title = clean_text(item.findtext("title"), 500)
        if not link or not title:
            continue
        guid = (item.findtext("guid") or "").strip() or hashlib.md5(link.encode()).hexdigest()
        items.append(
            {
                "guid": f"{source}:{guid}",
                "source": source,
                "title": title,
                "link": link,
                "summary": clean_text(item.findtext("description")),
                "published_at": parse_date(item.findtext("pubDate")),
            }
        )
    return items


def fetch_feed(source: str, url: str) -> list[dict]:
    return parse_rss(fetch(url), source)
