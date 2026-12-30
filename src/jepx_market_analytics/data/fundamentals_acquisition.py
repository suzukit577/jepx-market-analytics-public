"""Fetch public fundamentals by month or year and save raw snapshots with retrieval records."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from pathlib import Path

from jepx_market_analytics.data.fuel_import import download_fuel_import_csv
from jepx_market_analytics.data.fundamentals_config import load_fundamentals_config
from jepx_market_analytics.data.occto import SOURCE_PAGE, OcctoBulkClient
from jepx_market_analytics.data.raw_snapshot import raw_snapshot_exists, save_raw_snapshot
from jepx_market_analytics.data.unit_generation_download import ROOT, UnitGenerationClient
from jepx_market_analytics.data.weather import DOWNLOAD_URL, download_weather_csv


def _months(start: date, end: date) -> list[tuple[date, date]]:
    """Split inclusive ranges at month boundaries to fit provider limits."""
    periods = []
    current = start.replace(day=1)
    while current <= end:
        last = date(current.year, current.month, monthrange(current.year, current.month)[1])
        periods.append((max(start, current), min(end, last)))
        current = last.replace(day=1) if last.month < 12 else date(last.year + 1, 1, 1)
        if last.month < 12:
            current = date(last.year, last.month + 1, 1)
    return periods


def _years(start: date, end: date) -> list[tuple[date, date]]:
    """Split inclusive ranges by calendar year to respect JMA request limits."""
    return [
        (max(start, date(year, 1, 1)), min(end, date(year, 12, 31)))
        for year in range(start.year, end.year + 1)
    ]


def _save_snapshot(
    path: Path,
    payload: bytes,
    *,
    provider: str,
    dataset: str,
    source_url: str,
    period_start: date,
    period_end: date,
    response_headers: dict[str, str | None] | None = None,
) -> None:
    """Save original bytes and retrieval records with hashes as immutable raw inputs."""
    save_raw_snapshot(
        path,
        payload,
        metadata={
            "provider": provider,
            "dataset": dataset,
            "source_url": source_url,
            "period_start": period_start,
            "period_end": period_end,
            "response_headers": response_headers or {},
        },
    )


def _already_complete(path: Path) -> bool:
    """Avoid repeat downloads when both the raw file and retrieval record exist."""
    return raw_snapshot_exists(path)


def acquire_fundamentals(config_path: Path) -> None:
    """
    Fetch demand, unit generation, weather and fuel imports infrequently from official sources.
    """
    # Raw acquisition works before the market database is built.
    config = load_fundamentals_config(config_path, verify_database=False)
    start, end = config.window.delivery_start, config.window.delivery_end

    demand_client = OcctoBulkClient()
    demand_client.open()
    for period_start, period_end in _months(start, end):
        path = config.demand.raw_dir / f"occto-demand-{period_start:%Y-%m}.csv"
        if _already_complete(path):
            continue
        demand_result = demand_client.download_area_demand(
            period_start, period_end, tuple(config.demand.area_codes)
        )
        _save_snapshot(
            path,
            demand_result.payload,
            provider="OCCTO",
            dataset="area_demand_hour",
            source_url=SOURCE_PAGE,
            period_start=period_start,
            period_end=period_end,
            response_headers=demand_result.response_headers,
        )

    generation_client = UnitGenerationClient(config.generation.request_delay_seconds)
    generation_client.open()
    for period_start, period_end in _months(start, end):
        path = config.generation.raw_dir / f"occto-generation-{period_start:%Y-%m}.csv"
        if _already_complete(path):
            continue
        generation_result = generation_client.download(
            period_start,
            period_end,
            tuple(config.generation.area_codes),
            tuple(config.generation.fuel_codes),
        )
        _save_snapshot(
            path,
            generation_result.payload,
            provider="OCCTO",
            dataset="unit_generation_interval",
            source_url=ROOT,
            period_start=period_start,
            period_end=period_end,
            response_headers={
                **generation_result.response_headers,
                "Matched-Units": str(generation_result.matched_units),
            },
        )

    for period_start, period_end in _years(start, end):
        path = config.weather.raw_dir / f"jma-weather-{period_start:%Y}.csv"
        if _already_complete(path):
            continue
        payload = download_weather_csv(config.weather.station_id, period_start, period_end)
        _save_snapshot(
            path,
            payload,
            provider="JMA",
            dataset="weather_observation_hour",
            source_url=DOWNLOAD_URL,
            period_start=period_start,
            period_end=period_end,
        )
    for year in config.fuel_import.years:
        path = config.fuel_import.raw_dir / f"estat-fuel-import-{year}.csv"
        if _already_complete(path):
            continue
        payload, source_url, headers = download_fuel_import_csv(year)
        _save_snapshot(
            path,
            payload,
            provider="MOF-e-Stat",
            dataset="fuel_import_month",
            source_url=source_url,
            period_start=date(year, 1, 1),
            period_end=date(year, 12, 31),
            response_headers=headers,
        )
