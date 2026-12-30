"""Download unit generation CSVs from the OCCTO public site."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import date
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.http import public_data_headers

ROOT = "https://hatsuden-kokai.occto.or.jp/hks-web-public"
AREA_CODES = tuple(f"{value:02d}" for value in range(1, 11))
FUEL_CODES = tuple(f"{value:02d}" for value in range(1, 10))
REQUEST_TIMEOUT_SECONDS = 180


@dataclass(frozen=True)
class UnitGenerationDownload:
    """Keep the search count and CSV bytes from the same session."""

    payload: bytes
    matched_units: int
    response_headers: dict[str, str | None]


class UnitGenerationClient:
    """Handle disclaimer acceptance, search and download in one short-lived session."""

    def __init__(self, request_delay_seconds: float = 1.0) -> None:
        """Keep a minimum delay between requests to the public server."""
        if request_delay_seconds < 1.0:
            raise ValueError("OCCTO unit-generation requests require at least one second delay.")
        self._opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self._request_delay_seconds = request_delay_seconds
        self._last_request_at = 0.0

    def _read(self, request: Request) -> tuple[bytes, dict[str, str | None]]:
        """Space requests, retry transient network failures and return the body and headers."""
        for attempt in range(3):
            # Measure request intervals with a monotonic clock to avoid wall clock adjustments.
            remaining = self._request_delay_seconds - (time.monotonic() - self._last_request_at)
            if remaining > 0.0:
                time.sleep(remaining)
            try:
                with self._opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                    payload = response.read()
                    headers = {
                        name: response.headers.get(name)
                        for name in (
                            "Content-Type",
                            "Content-Disposition",
                            "Date",
                            "Last-Modified",
                        )
                    }
                self._last_request_at = time.monotonic()
                return payload, headers
            except HTTPError as exc:
                if not 500 <= exc.code < 600 or attempt == 2:
                    raise
            except URLError:
                if attempt == 2:
                    raise
            self._last_request_at = time.monotonic()
            time.sleep(2**attempt)
        raise AssertionError("OCCTO generation retry loop terminated without a response.")

    @staticmethod
    def _request(path: str, *, data: bytes | None = None, accept: str = "text/html") -> Request:
        """Use common client identification and format headers for every request."""
        headers = public_data_headers(accept)
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        return Request(ROOT + path, data=data, headers=headers, method="POST" if data else "GET")

    def open(self) -> None:
        """Read and accept the disclaimer explicitly to establish a search session."""
        # Preserve page order because search and CSV retrieval share a cookie session.
        self._read(self._request("/disclaimer-agree"))
        self._read(
            self._request("/disclaimer-agree/next", data=urlencode({"agreed": "0"}).encode())
        )
        self._read(self._request("/info/hks"))

    def download(
        self,
        start: date,
        end: date,
        area_codes: tuple[str, ...],
        fuel_codes: tuple[str, ...],
    ) -> UnitGenerationDownload:
        """Search up to 31 days by area and fuel and download all results as CSV."""
        if start > end or (end - start).days > 30:
            raise ValueError("OCCTO unit-generation request must stay within 31 days.")
        if not area_codes or set(area_codes) - set(AREA_CODES):
            raise ValueError("OCCTO unit-generation area code is invalid.")
        if not fuel_codes or set(fuel_codes) - set(FUEL_CODES):
            raise ValueError("OCCTO unit-generation fuel code is invalid.")
        parameters: list[tuple[str, str]] = [
            ("htdnsCd", ""),
            ("htdnsNm", ""),
            ("unitNm", ""),
            *(("areaCheckbox", code) for code in area_codes),
            *(("hatudenHosikiCheckbox", code) for code in fuel_codes),
            ("tgtDateDateFrom", start.strftime("%Y/%m/%d")),
            ("tgtDateDateTo", end.strftime("%Y/%m/%d")),
        ]
        search_payload, _ = self._read(
            self._request(
                "/info/hks/search",
                data=urlencode(parameters).encode(),
                accept="application/json",
            )
        )
        try:
            search: object = json.loads(search_payload.decode("utf-8", errors="strict"))
            if not isinstance(search, dict) or not isinstance(search.get("count"), int):
                raise ValueError
            matched_units = search["count"]
        except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
            raise DataError("OCCTO unit-generation search returned malformed JSON.") from exc
        payload, headers = self._read(
            self._request("/info/hks/downloadCsv", accept="text/csv,application/octet-stream")
        )
        disposition = headers.get("Content-Disposition") or ""
        # Accept only attachments to avoid saving an HTTP 200 page as CSV.
        if "attachment" not in disposition.lower():
            raise DataError("OCCTO unit-generation screen did not return a CSV attachment.")
        return UnitGenerationDownload(payload, matched_units, headers)
