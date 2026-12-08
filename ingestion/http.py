"""HTTP-клиент на стандартной библиотеке: таймауты, ретраи с экспоненциальной паузой.

Сертификаты. С 2026 года сайты Мосбиржи используют цепочку Russian Trusted Root CA
(НУЦ Минцифры), которой нет в стандартных хранилищах Linux, macOS и GitHub Actions.
Проверку TLS мы не отключаем: если задан EXTRA_CA_BUNDLE (PEM с корневым и выпускающим
сертификатами) или есть файл certs/russian_trusted_ca.pem, он добавляется к системным
корням — только внутри процесса загрузчика, системное хранилище не трогаем.
"""

from __future__ import annotations

import functools
import json
import logging
import os
import pathlib
import ssl
import time
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

USER_AGENT = "moex-dwh/1.0 (+https://github.com/wishka/moex-dwh)"
RETRY_STATUS = {429, 500, 502, 503, 504}
DEFAULT_CA_FILE = pathlib.Path(__file__).resolve().parents[1] / "certs" / "russian_trusted_ca.pem"

CERT_HELP = (
    "TLS-сертификат сайта не прошёл проверку. Сайты Мосбиржи подписаны Russian Trusted Root CA: "
    "скачайте сертификаты (см. README, раздел «Сертификаты») и укажите путь в EXTRA_CA_BUNDLE."
)


@functools.lru_cache(maxsize=1)
def ssl_context() -> ssl.SSLContext:
    """Системные корни + дополнительный бандл, если он есть. Проверка имени и цепочки остаётся включённой."""
    ctx = ssl.create_default_context()
    extra = os.environ.get("EXTRA_CA_BUNDLE") or (str(DEFAULT_CA_FILE) if DEFAULT_CA_FILE.exists() else None)
    if extra:
        ctx.load_verify_locations(cafile=extra)
        log.info("extra CA bundle loaded: %s", extra)
    return ctx


def _is_cert_error(exc: BaseException) -> bool:
    reason = getattr(exc, "reason", exc)
    return isinstance(reason, ssl.SSLCertVerificationError)


def fetch(url: str, *, retries: int = 4, timeout: float = 20.0, backoff: float = 1.5) -> bytes:
    """Скачивает URL, повторяя запрос при сетевых ошибках и ответах 429/5xx.

    Ошибку проверки сертификата не повторяем: она не проходит сама.
    """
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl_context()) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRY_STATUS:
                raise
            last_exc = exc
        except (urllib.error.URLError, TimeoutError, ssl.SSLError) as exc:
            if _is_cert_error(exc):
                raise RuntimeError(f"{CERT_HELP} URL: {url}") from exc
            last_exc = exc
        if attempt < retries:
            pause = backoff * (2**attempt)
            log.warning("retry %s/%s for %s in %.1fs: %s", attempt + 1, retries, url, pause, last_exc)
            time.sleep(pause)
    raise RuntimeError(f"failed after {retries} retries: {url}") from last_exc


def fetch_json(url: str, **kwargs) -> dict:
    return json.loads(fetch(url, **kwargs))
