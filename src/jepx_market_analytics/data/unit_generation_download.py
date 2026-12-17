"""OCCTOユニット別発電実績の公開画面からCSVを取得する"""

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
    """検索件数と、同じセッションから返されたCSVバイト列を保持する"""

    payload: bytes
    matched_units: int
    response_headers: dict[str, str | None]


class UnitGenerationClient:
    """免責同意、検索、CSV取得を1つの短命なセッションで実行する"""

    def __init__(self, request_delay_seconds: float = 1.0) -> None:
        """公開サーバーへ連続要求を送らないため最小待機時間を保持する"""
        if request_delay_seconds < 1.0:
            raise ValueError("OCCTO unit-generation requests require at least one second delay.")
        self._opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self._request_delay_seconds = request_delay_seconds
        self._last_request_at = 0.0

    def _read(self, request: Request) -> tuple[bytes, dict[str, str | None]]:
        """要求間隔を守り、一時的な通信失敗を再試行して本文とheaderを返す"""
        for attempt in range(3):
            # wall clockの補正に影響されず要求間隔を測るため、単調時計を使う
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
        """取得者識別と形式を全要求で共通化する"""
        headers = public_data_headers(accept)
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        return Request(ROOT + path, data=data, headers=headers, method="POST" if data else "GET")

    def open(self) -> None:
        """免責画面を読み、明示同意を送って検索画面のセッションを確立する"""
        # 検索とCSV取得は同じcookie sessionを要求するため、画面遷移の順序を省略しない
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
        """31日以内の地域・燃種選択を検索し、その結果全件をCSVで取得する"""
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
        # HTTP 200の画面応答をCSVとして保存しないよう、添付応答だけを受理する
        if "attachment" not in disposition.lower():
            raise DataError("OCCTO unit-generation screen did not return a CSV attachment.")
        return UnitGenerationDownload(payload, matched_units, headers)
