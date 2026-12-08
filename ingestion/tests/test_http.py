import ssl
import urllib.error

import pytest

from ingestion import http


@pytest.fixture(autouse=True)
def _fresh_context(monkeypatch):
    http.ssl_context.cache_clear()
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    yield
    http.ssl_context.cache_clear()


def test_cert_error_is_not_retried(monkeypatch):
    calls = []

    def boom(req, timeout, context):
        calls.append(1)
        raise urllib.error.URLError(ssl.SSLCertVerificationError("self-signed certificate in certificate chain"))

    monkeypatch.setattr(http.urllib.request, "urlopen", boom)
    with pytest.raises(RuntimeError, match="Russian Trusted Root CA"):
        http.fetch("https://iss.moex.com/x")
    assert len(calls) == 1


def test_network_error_is_retried(monkeypatch):
    calls = []

    def flaky(req, timeout, context):
        calls.append(1)
        raise urllib.error.URLError("connection reset")

    monkeypatch.setattr(http.urllib.request, "urlopen", flaky)
    with pytest.raises(RuntimeError, match="failed after 2 retries"):
        http.fetch("https://iss.moex.com/x", retries=2)
    assert len(calls) == 3


def test_context_keeps_verification(monkeypatch, tmp_path):
    monkeypatch.delenv("EXTRA_CA_BUNDLE", raising=False)
    monkeypatch.setattr(http, "DEFAULT_CA_FILE", tmp_path / "missing.pem")
    ctx = http.ssl_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname


def test_bad_bundle_path_fails_loudly(monkeypatch, tmp_path):
    monkeypatch.setenv("EXTRA_CA_BUNDLE", str(tmp_path / "nope.pem"))
    with pytest.raises(FileNotFoundError):
        http.ssl_context()
