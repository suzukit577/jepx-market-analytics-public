"""Derive monthly fuel import unit cost proxies from e-Stat commodity CSVs."""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import Request

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.http import fetch, public_data_headers

LIST_URL = (
    "https://www.e-stat.go.jp/stat-search/files?"
    "page=1&layout=datalist&toukei=00350300&tstat=000001013141&cycle=1&"
    "tclass1=000001013192&tclass2=000001013194&tclass3val=0&metadata=1&data=1"
)
COMMODITIES = {
    "30101": "coal",
    "30301": "crude_oil",
    "3050103": "lng",
}
MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def _validated_estat_url(url: str) -> str:
    """Restrict downloads to e-Stat over HTTPS."""
    parsed = urlsplit(url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise DataError("e-Stat URL has an invalid port.") from exc
    if (
        parsed.scheme != "https"
        or parsed.hostname != "www.e-stat.go.jp"
        or port not in {None, 443}
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise DataError("e-Stat URL must use the official HTTPS origin.")
    return url


@dataclass(frozen=True)
class FuelImportMonth:
    """Represent national import volume, value and unit cost proxy for one fuel and month."""

    month_start: date
    commodity_code: str
    fuel_id: str
    quantity_unit: str
    quantity: float
    value_jpy: float
    unit_value_jpy_per_unit: float


class _LinkParser(HTMLParser):
    """Extract only destination links from e-Stat results."""

    def __init__(self) -> None:
        """Start an empty list preserving link order."""
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep nonempty href values from anchors only."""
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self.links.append(href)


def _read_url(url: str, accept: str) -> tuple[bytes, dict[str, str | None]]:
    """Use an identifying request header and return response details for provenance."""
    request = Request(_validated_estat_url(url), headers=public_data_headers(accept), method="GET")
    response = fetch(request, timeout=180, min_interval=1.0)
    return response.payload, response.headers


def _links(payload: bytes, source: str) -> list[str]:
    """Parse e-Stat HTML as UTF-8 and resolve relative URLs."""
    try:
        text = payload.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise DataError("e-Stat search page is not valid UTF-8.") from exc
    parser = _LinkParser()
    parser.feed(text)
    return [urljoin(source, link) for link in parser.links]


def download_fuel_import_csv(year: int) -> tuple[bytes, str, dict[str, str | None]]:
    """Find and fetch the commodity import CSV covering the latest month of the requested year."""
    if year < 2020 or year > date.today().year:
        raise ValueError("Fuel import year is outside the supported public-data period.")
    list_payload, _ = _read_url(LIST_URL, "text/html")
    year_token = f"year={year}0"
    # Resolve changing download URLs from the official listing each time.
    year_pages = [link for link in _links(list_payload, LIST_URL) if year_token in link]
    if not year_pages:
        raise DataError(f"e-Stat has no principal-commodity import page for {year}.")
    detail_payload, _ = _read_url(year_pages[0], "text/html")
    downloads = [
        link
        for link in _links(detail_payload, year_pages[0])
        if "/stat-search/file-download?" in link and "fileKind=1" in link
    ]
    if not downloads:
        raise DataError(f"e-Stat has no CSV download for principal-commodity imports in {year}.")
    payload, headers = _read_url(downloads[0], "text/csv,application/octet-stream")
    return payload, downloads[0], headers


def parse_fuel_import_csv(payload: bytes) -> tuple[FuelImportMonth, ...]:
    """
    Select three fuels from national imports and convert thousands of yen to yen for monthly
    proxies.
    """
    try:
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig", errors="strict")))
        required = {"Exp or Imp", "Year", "Commodity", "Unit"}
        required.update(f"Quantity-{month}" for month in MONTHS)
        required.update(f"Value-{month}" for month in MONTHS)
        if reader.fieldnames is None or not required <= set(reader.fieldnames):
            raise DataError("e-Stat fuel import CSV has an unexpected schema.")
        records: list[FuelImportMonth] = []
        for line, row in enumerate(reader, start=2):
            commodity = row["Commodity"].strip().strip("'").strip()
            if commodity not in COMMODITIES:
                continue
            if row["Exp or Imp"].strip() != "2":
                raise DataError(f"e-Stat fuel line {line}: record is not import data.")
            try:
                year = int(row["Year"])
            except ValueError as exc:
                raise DataError(f"e-Stat fuel line {line}: invalid year.") from exc
            unit = row["Unit"].strip()
            if not unit:
                raise DataError(f"e-Stat fuel line {line}: quantity unit is empty.")
            for month_number, month in enumerate(MONTHS, start=1):
                try:
                    quantity = float(row[f"Quantity-{month}"])
                    value_jpy = float(row[f"Value-{month}"]) * 1_000.0
                except ValueError as exc:
                    raise DataError(f"e-Stat fuel line {line}: invalid monthly value.") from exc
                # Exclude zeros used as placeholders for unpublished months in the current year.
                if quantity == 0.0 and value_jpy == 0.0:
                    continue
                if quantity <= 0.0 or value_jpy <= 0.0:
                    raise DataError(
                        f"e-Stat fuel line {line}: quantity and value must be positive."
                    )
                # Convert amounts in thousands of yen to yen per unit for comparison.
                unit_value = value_jpy / quantity
                if not math.isfinite(unit_value):
                    raise DataError(f"e-Stat fuel line {line}: unit value is not finite.")
                records.append(
                    FuelImportMonth(
                        date(year, month_number, 1),
                        commodity,
                        COMMODITIES[commodity],
                        unit,
                        quantity,
                        value_jpy,
                        unit_value,
                    )
                )
    except (UnicodeError, csv.Error) as exc:
        raise DataError("e-Stat fuel import source is not valid UTF-8 CSV.") from exc
    if not records or {record.fuel_id for record in records} != set(COMMODITIES.values()):
        raise DataError("e-Stat fuel import CSV does not contain all required fuels.")
    return tuple(sorted(records, key=lambda row: (row.month_start, row.fuel_id)))
