"""Share identifying headers, request pacing and retries across public data sources."""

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
    """Hold unvalidated response bytes and HTTP headers for provenance."""

    payload: bytes
    headers: dict[str, str | None]


def public_data_headers(accept: str) -> dict[str, str]:
    """Return an identifying User-Agent and the expected response format."""
    return {"User-Agent": USER_AGENT, "Accept": accept}


def _wait_for_interval(request: Request, min_interval: float) -> None:
    """Enforce minimum request spacing per provider within this process."""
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
    """Pace HTTPS requests and retry only transient network errors and 5xx responses."""
    if urlsplit(request.full_url).scheme != "https":
        raise ValueError("Public-data requests must use HTTPS.")
    if timeout <= 0.0 or min_interval < 0.0 or retries < 0 or backoff_seconds < 0.0:
        raise ValueError("HTTP timeout and retry settings must be non-negative and meaningful.")
    for attempt in range(retries + 1):
        _wait_for_interval(request, min_interval)
        try:
            # Check for HTTPS immediately before use to reject file URLs and custom schemes.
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
