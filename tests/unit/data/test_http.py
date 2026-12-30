"""Check public HTTP download pacing and retries."""

import io
from email.message import Message
from urllib.error import HTTPError
from urllib.request import Request

import pytest

from jepx_market_analytics.data import http


class _Response(io.BytesIO):
    """Provide a context manager with synthetic bytes and response headers."""

    def __init__(self, payload: bytes) -> None:
        super().__init__(payload)
        self.headers = Message()
        self.headers["Content-Type"] = "text/csv"


def test_fetch_retries_server_error_with_exponential_backoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Retry transient 5xx responses up to the limit and return the response."""
    calls = 0
    sleeps: list[float] = []

    def open_request(request: Request, timeout: float) -> _Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise HTTPError(request.full_url, 503, "unavailable", Message(), None)
        return _Response(b"value\n")

    monkeypatch.setattr(http, "urlopen", open_request)
    monkeypatch.setattr("jepx_market_analytics.data.http.time.sleep", sleeps.append)
    monkeypatch.setattr("jepx_market_analytics.data.http.time.monotonic", lambda: float(calls))
    http._last_request_at.clear()

    response = http.fetch(
        Request("https://example.com/data.csv"),
        timeout=10,
        min_interval=0.0,
        retries=2,
        backoff_seconds=0.5,
    )

    assert calls == 3
    assert sleeps == [0.5, 1.0]
    assert response.payload == b"value\n"
    assert response.headers["Content-Type"] == "text/csv"


def test_fetch_rejects_non_https_request() -> None:
    """Reject plain HTTP before making any network request."""
    with pytest.raises(ValueError, match="HTTPS"):
        http.fetch(Request("http://example.com/data.csv"), timeout=10)
