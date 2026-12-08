"""HTTP-клиент на стандартной библиотеке: таймауты, ретраи с экспоненциальной паузой."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

USER_AGENT = "moex-dwh/1.0 (+https://github.com/wishka/moex-dwh)"
RETRY_STATUS = {429, 500, 502, 503, 504}


def fetch(url: str, *, retries: int = 4, timeout: float = 20.0, backoff: float = 1.5) -> bytes:
    """Скачивает URL, повторяя запрос при сетевых ошибках и ответах 429/5xx."""
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRY_STATUS:
                raise
            last_exc = exc
        except (urllib.error.URLError, TimeoutError) as exc:
            last_exc = exc
        if attempt < retries:
            pause = backoff * (2**attempt)
            log.warning("retry %s/%s for %s in %.1fs: %s", attempt + 1, retries, url, pause, last_exc)
            time.sleep(pause)
    raise RuntimeError(f"failed after {retries} retries: {url}") from last_exc


def fetch_json(url: str, **kwargs) -> dict:
    return json.loads(fetch(url, **kwargs))
