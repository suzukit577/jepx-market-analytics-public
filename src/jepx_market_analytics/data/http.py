"""公開データ取得の識別header、間隔制御、再試行を共通化する"""

from __future__ import annotations

import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

USER_AGENT = "jepx-market-analytics/0.1 public-data-acquisition"
_RESPONSE_HEADER_NAMES = (
    "Content-Type",
    "Content-Disposition",
    "ETag",
    "Last-Modified",
    "Date",
)
_last_request_at: dict[str, float] = {}


@dataclass(frozen=True)
class FetchResponse:
    """検証前の応答バイト列と来歴に残すHTTP headerを保持する"""

    payload: bytes
    headers: dict[str, str | None]


def public_data_headers(accept: str) -> dict[str, str]:
    """取得目的を識別できるUser-Agentと期待する応答形式を返す"""
    return {"User-Agent": USER_AGENT, "Accept": accept}


def _wait_for_interval(request: Request, min_interval: float) -> None:
    """同じ提供元への要求間隔を単一process内で下限以上に保つ"""
    host = urlsplit(request.full_url).netloc
    previous = _last_request_at.get(host)
    now = time.monotonic()
    if previous is not None:
        remaining = min_interval - (now - previous)
        if remaining > 0.0:
            time.sleep(remaining)
    _last_request_at[host] = time.monotonic()


def fetch(
    request: Request,
    *,
    timeout: float,
    min_interval: float = 1.0,
    retries: int = 2,
    backoff_seconds: float = 1.0,
) -> FetchResponse:
    """HTTPS要求を間隔制御し、一時的な通信失敗と5xxだけを再試行する"""
    if urlsplit(request.full_url).scheme != "https":
        raise ValueError("Public-data requests must use HTTPS.")
    if timeout <= 0.0 or min_interval < 0.0 or retries < 0 or backoff_seconds < 0.0:
        raise ValueError("HTTP timeout and retry settings must be non-negative and meaningful.")
    for attempt in range(retries + 1):
        _wait_for_interval(request, min_interval)
        try:
            # HTTPS schemeを直前に検査し、file URLと独自schemeを拒否する
            with urlopen(request, timeout=timeout) as response:  # nosec B310
                return FetchResponse(
                    payload=bytes(response.read()),
                    headers={name: response.headers.get(name) for name in _RESPONSE_HEADER_NAMES},
                )
        except HTTPError as exc:
            if not 500 <= exc.code < 600 or attempt == retries:
                raise
        except URLError:
            if attempt == retries:
                raise
        time.sleep(backoff_seconds * 2**attempt)
    raise AssertionError("HTTP retry loop terminated without a response or exception.")
