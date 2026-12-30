"""Fetch monthly CSVs from the official OCCTO download page."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.http import public_data_headers
from jepx_market_analytics.data.occto_form import OcctoFormState

SOURCE_PAGE = "https://www.occto.or.jp/institution/keitoujouhou/index.html"
SYSTEM_ROOT = "https://occtonet3.occto.or.jp/public/dfw/RP11/OCCTO"
LOGIN_URL = f"{SYSTEM_ROOT}/SD/LOGIN_login"
SCREEN_URL = f"{SYSTEM_ROOT}/SD/CF01S010C"
SCREEN_ENTRY_URL = f"{SCREEN_URL}?fwExtention.pathInfo=CF01S010C"
MAX_DOWNLOAD_ROWS = 150_000
REQUEST_TIMEOUT_SECONDS = 180

# This section name appears in the bulk selection summary. Equipment names come from the CSV.
AREA_SELECTIONS = {
    "01": "hkd",
    "02": "thk",
    "03": "tko",
    "04": "chb",
    "05": "hkr",
    "06": "kns",
    "07": "cgk",
    "08": "skk",
    "09": "kys",
    "10": "oki",
}

AREA_DATA_KINDS = frozenset(
    {
        "04",
        "05",
        "06",
        "12",
        "13",
        "14",
        "15",
        "16",
        "17",
        "18",
        "19",
        "20",
        "21",
        "22",
        "23",
        "24",
        "25",
        "26",
        "27",
        "28",
        "29",
        "30",
        "31",
        "32",
    }
)
INTERCONNECTOR_DATA_KINDS = frozenset({"04", "05", "06", "07", "11", "12"})

SELECTION_LABELS = {
    "01": "北海道-本州間",
    "02": "東北-東京間",
    "03": "東京-中部間",
    "04": "中部-関西間",
    "05": "中部-北陸間",
    "06": "北陸-関西間",
    "07": "関西-中国間",
    "08": "関西-四国間",
    "09": "中国-四国間",
    "10": "中国-九州間",
    "11": "中部・関西-北陸間（北陸フェンス）",
    "14": "中部-北陸・関西間（中部フェンス）",
    "15": "中部・北陸-関西間（関西フェンス）",
}


@dataclass(frozen=True)
class OcctoDownload:
    """Store CSV bytes and headers used for auditing."""

    payload: bytes
    response_headers: dict[str, str | None]


class OcctoBulkClient:
    """Manage the session and page token required by the public form."""

    def __init__(self, request_delay_seconds: float = 1.0) -> None:
        """Initialize an opener with cookies held only in memory."""
        if request_delay_seconds < 1.0:
            raise ValueError("OCCTO bulk-download requests require at least one second delay.")
        self._opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self._state: OcctoFormState | None = None
        self._request_delay_seconds = request_delay_seconds
        self._last_request_at = 0.0

    @staticmethod
    def _headers(accept: str, *, ajax: bool = False) -> dict[str, str]:
        """Assemble client identification, referrer, expected format and Ajax headers."""
        headers = {**public_data_headers(accept), "Referer": SOURCE_PAGE}
        if ajax:
            headers["sdReqType"] = "AJAX"
        return headers

    def _read(self, request: Request) -> tuple[bytes, dict[str, str | None]]:
        """Space requests, retry transient network failures and return the body and headers."""
        for attempt in range(3):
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
        raise AssertionError("OCCTO retry loop terminated without a response or exception.")

    def open(self) -> None:
        """Open the bulk form via the public menu to initialize options and tokens."""
        login = Request(LOGIN_URL, headers=self._headers("text/html"), method="GET")
        self._read(login)
        screen = Request(
            SCREEN_ENTRY_URL,
            data=b"",
            headers=self._headers("text/html"),
            method="POST",
        )
        html, _ = self._read(screen)
        self._state = OcctoFormState.from_html(html)
        self._ajax("reference", "initDisplay")

    def _require_state(self) -> OcctoFormState:
        """Reject requests made before opening the form."""
        if self._state is None:
            raise DataError("OCCTO bulk-download screen is not initialized.")
        return self._state

    def _ajax(self, action: str, sub_action: str) -> None:
        """Submit form state and apply the server-validated response."""
        state = self._require_state()
        state.set_action(action, sub_action)
        request = Request(
            SCREEN_URL,
            data=state.encode(),
            headers={
                **self._headers("application/json", ajax=True),
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            },
            method="POST",
        )
        payload, _ = self._read(request)
        state.merge_json(payload)

    def _select(self, start: date, end: date, codes: tuple[str, ...]) -> None:
        """Select only observed flows, an inclusive date range and target interconnectors."""
        state = self._require_state()
        selected = {"rklDataKnd": "11"}
        selected.update({f"rkl{int(code)}": code for code in codes})
        state.select(selected)
        state.values.update(
            {
                "tabSntk": "0",
                "rklNngpFrom": start.strftime("%Y/%m/%d"),
                "rklNngpTo": end.strftime("%Y/%m/%d"),
                "checkedRklNmHdn": ",".join(SELECTION_LABELS[code] for code in codes),
            }
        )

    def _select_area_demand(self, start: date, end: date, area_codes: tuple[str, ...]) -> None:
        """Select only observed demand, an inclusive date range and target areas."""
        self._select_area_data("12", start, end, area_codes)

    def _select_area_data(
        self,
        data_kind: str,
        start: date,
        end: date,
        area_codes: tuple[str, ...],
    ) -> None:
        """Select only the requested area information, inclusive dates and target areas."""
        state = self._require_state()
        selected = {"areaDataKnd": data_kind}
        selected.update({AREA_SELECTIONS[code]: code for code in area_codes})
        state.select(selected)
        state.values.update(
            {
                "tabSntk": "1",
                "areaNngpFrom": start.strftime("%Y/%m/%d"),
                "areaNngpTo": end.strftime("%Y/%m/%d"),
            }
        )

    def _select_interconnector_data(
        self,
        data_kind: str,
        start: date,
        end: date,
        codes: tuple[str, ...],
    ) -> None:
        """
        Select only the requested interconnector information, inclusive dates and target sections.
        """
        state = self._require_state()
        selected = {"rklDataKnd": data_kind}
        selected.update({f"rkl{int(code)}": code for code in codes})
        state.select(selected)
        state.values.update(
            {
                "tabSntk": "0",
                "rklNngpFrom": start.strftime("%Y/%m/%d"),
                "rklNngpTo": end.strftime("%Y/%m/%d"),
                "checkedRklNmHdn": ",".join(SELECTION_LABELS[code] for code in codes),
            }
        )

    def _download_selected(self, select: Callable[[], None], label: str) -> OcctoDownload:
        """Validate selections on the form before downloading the CSV in the same session."""
        select()
        self._ajax("reference", "print")
        select()
        self._ajax("reference", "ok")
        select()
        state = self._require_state()
        state.set_action("reference", "download")
        request = Request(
            SCREEN_URL,
            data=state.encode(),
            headers={
                **self._headers("text/csv,application/octet-stream"),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        payload, headers = self._read(request)
        disposition = headers.get("Content-Disposition") or ""
        if "attachment" not in disposition.lower():
            raise DataError(f"OCCTO did not return a {label} CSV attachment.")
        return OcctoDownload(payload, headers)

    def download_area_data(
        self,
        data_kind: str,
        start: date,
        end: date,
        area_codes: tuple[str, ...],
    ) -> OcctoDownload:
        """
        Fetch area data such as supply and demand forecasts, reserve margins and grid constraints as
        CSV.
        """
        if start > end:
            raise ValueError("OCCTO area-data dates must be ordered.")
        if data_kind not in AREA_DATA_KINDS:
            raise ValueError("OCCTO area-data kind is not supported by the archive.")
        unknown = set(area_codes) - AREA_SELECTIONS.keys()
        if unknown or len(set(area_codes)) != len(area_codes) or not area_codes:
            raise ValueError("OCCTO area-data area codes are invalid, empty, or duplicated.")
        return self._download_selected(
            lambda: self._select_area_data(data_kind, start, end, area_codes),
            "area-data",
        )

    def download_interconnector_data(
        self,
        data_kind: str,
        start: date,
        end: date,
        codes: tuple[str, ...],
    ) -> OcctoDownload:
        """
        Fetch interconnector data such as available capacity plans and application suspensions as
        CSV.
        """
        if start > end:
            raise ValueError("OCCTO interconnector-data dates must be ordered.")
        if data_kind not in INTERCONNECTOR_DATA_KINDS:
            raise ValueError("OCCTO interconnector-data kind is not supported by the archive.")
        unknown = set(codes) - SELECTION_LABELS.keys()
        if unknown or len(set(codes)) != len(codes) or not codes:
            raise ValueError("OCCTO interconnector codes are invalid, empty, or duplicated.")
        if data_kind == "11" and ((end - start).days + 1) * 288 * len(codes) > MAX_DOWNLOAD_ROWS:
            raise ValueError("OCCTO flow request can exceed the 150000-row limit.")
        return self._download_selected(
            lambda: self._select_interconnector_data(data_kind, start, end, codes),
            "interconnector-data",
        )

    def download_area_demand(
        self, start: date, end: date, area_codes: tuple[str, ...]
    ) -> OcctoDownload:
        """Download one CSV of hourly area demand within a calendar month."""
        if start > end or (start.year, start.month) != (end.year, end.month):
            raise ValueError("OCCTO demand request must stay inside one calendar month.")
        unknown = set(area_codes) - AREA_SELECTIONS.keys()
        if unknown or len(set(area_codes)) != len(area_codes) or not area_codes:
            raise ValueError("OCCTO demand area codes are invalid, empty, or duplicated.")
        return self._download_selected(
            lambda: self._select_area_demand(start, end, area_codes),
            "demand",
        )

    def download_month(
        self,
        start: date,
        end: date,
        codes: tuple[str, ...],
    ) -> OcctoDownload:
        """Download one monthly flow CSV within the 150,000-row limit."""
        if start > end or (start.year, start.month) != (end.year, end.month):
            raise ValueError("OCCTO bulk request must stay inside one calendar month.")
        unknown = set(codes) - SELECTION_LABELS.keys()
        if unknown or len(set(codes)) != len(codes):
            raise ValueError("OCCTO interconnector codes are invalid or duplicated.")
        rows_upper_bound = ((end - start).days + 1) * 288 * len(codes)
        if rows_upper_bound > MAX_DOWNLOAD_ROWS:
            raise ValueError("OCCTO bulk request can exceed the 150000-row limit.")
        return self._download_selected(lambda: self._select(start, end, codes), "flow")
