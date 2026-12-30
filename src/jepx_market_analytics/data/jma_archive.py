"""Pin required JMA observations and forecasts from official sources."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime
from urllib.request import Request

from jepx_market_analytics.data.contracts import DataError
from jepx_market_analytics.data.http import fetch, public_data_headers
from jepx_market_analytics.data.public_archive_config import (
    JmaForecastArchiveConfig,
    JmaObservationArchiveConfig,
)
from jepx_market_analytics.data.raw_snapshot import raw_snapshot_exists, save_raw_snapshot
from jepx_market_analytics.data.weather import DOWNLOAD_URL as JMA_OBSERVATION_URL
from jepx_market_analytics.data.weather import download_weather_csv, parse_weather_csv

logger = logging.getLogger(__name__)
JMA_FORECAST_ROOT = "https://www.jma.go.jp/bosai/forecast/data/forecast"


@dataclass(frozen=True)
class JmaForecastArea:
    """Store representative JMA prefectural forecast zones by power area."""

    area_id: str
    office_code: str
    office_name: str


JMA_FORECAST_AREAS = (
    JmaForecastArea("hokkaido", "016000", "石狩・空知・後志地方"),
    JmaForecastArea("tohoku", "040000", "宮城県"),
    JmaForecastArea("tokyo", "130000", "東京都"),
    JmaForecastArea("chubu", "230000", "愛知県"),
    JmaForecastArea("hokuriku", "170000", "石川県"),
    JmaForecastArea("kansai", "270000", "大阪府"),
    JmaForecastArea("chugoku", "340000", "広島県"),
    JmaForecastArea("shikoku", "370000", "香川県"),
    JmaForecastArea("kyushu", "400000", "福岡県"),
    JmaForecastArea("okinawa", "471000", "沖縄本島地方"),
)


@dataclass(frozen=True)
class JmaObservationStation:
    """Store representative weather station IDs by power area."""

    area_id: str
    station_id: str
    station_name: str


JMA_OBSERVATION_STATIONS = (
    JmaObservationStation("hokkaido", "s47412", "札幌"),
    JmaObservationStation("tohoku", "s47590", "仙台"),
    JmaObservationStation("tokyo", "s47662", "東京"),
    JmaObservationStation("chubu", "s47636", "名古屋"),
    JmaObservationStation("hokuriku", "s47605", "金沢"),
    JmaObservationStation("kansai", "s47772", "大阪"),
    JmaObservationStation("chugoku", "s47765", "広島"),
    JmaObservationStation("shikoku", "s47891", "高松"),
    JmaObservationStation("kyushu", "s47807", "福岡"),
    JmaObservationStation("okinawa", "s47936", "那覇"),
)


def _validate_jma_forecast(payload: bytes) -> tuple[datetime, int]:
    """Validate JMA forecast JSON and return the latest issue time and series count."""
    try:
        document: object = json.loads(payload.decode("utf-8", errors="strict"))
        if not isinstance(document, list) or not document:
            raise ValueError
        reports = [item for item in document if isinstance(item, dict)]
        report_times = [
            datetime.fromisoformat(str(item["reportDatetime"]))
            for item in reports
            if "reportDatetime" in item
        ]
        series_count = sum(
            len(series) for item in reports if isinstance((series := item.get("timeSeries")), list)
        )
    except (UnicodeError, json.JSONDecodeError, ValueError, KeyError) as exc:
        raise DataError("JMA forecast response is malformed.") from exc
    if not report_times or series_count == 0:
        raise DataError("JMA forecast response has no issuance time or time series.")
    return max(report_times), series_count


def acquire_jma_forecasts(config: JmaForecastArchiveConfig) -> int:
    """Save forecasts with issue times for representative prefectures in ten power areas."""
    completed = 0
    for area in JMA_FORECAST_AREAS:
        url = f"{JMA_FORECAST_ROOT}/{area.office_code}.json"
        response = fetch(
            Request(url, headers=public_data_headers("application/json"), method="GET"),
            timeout=30,
            min_interval=config.request_delay_seconds,
        )
        issued_at, series_count = _validate_jma_forecast(response.payload)
        filename = f"jma-forecast-{area.office_code}-{issued_at:%Y%m%dT%H%M%S%z}.json"
        target = config.raw_dir / area.area_id / filename
        if raw_snapshot_exists(target):
            completed += 1
            continue
        save_raw_snapshot(
            target,
            response.payload,
            metadata={
                "provider": "Japan Meteorological Agency (JMA)",
                "dataset": "prefectural_forecast",
                "source_url": url,
                "method": "GET",
                "area_id": area.area_id,
                "office_code": area.office_code,
                "office_name": area.office_name,
                "issued_at": issued_at,
                "grain": "発表時刻・予報対象時刻・予報区域",
                "definition": "天気、降水確率、風、波、最高最低気温の府県天気予報",
                "purpose": "予測時点で利用可能な気象見通しを将来分から保存する",
                "series_count": series_count,
                "response_headers": response.headers,
            },
        )
        completed += 1
        logger.info("Saved JMA forecast: area=%s, issued_at=%s", area.area_id, issued_at)
    return completed


def acquire_jma_observations(config: JmaObservationArchiveConfig) -> int:
    """Save hourly readings by calendar year for representative stations in ten power areas."""
    completed = 0
    for station in JMA_OBSERVATION_STATIONS:
        for year in range(config.start_date.year, config.end_date.year + 1):
            period_start = max(config.start_date, date(year, 1, 1))
            period_end = min(config.end_date, date(year, 12, 31))
            filename = f"jma-weather-{station.station_id}-{year}.csv"
            target = config.raw_dir / station.area_id / filename
            if raw_snapshot_exists(
                target,
                expected_metadata={
                    "dataset": "weather_observation_hour",
                    "period_start": period_start.isoformat(),
                    "period_end": period_end.isoformat(),
                    "station_id": station.station_id,
                },
            ):
                completed += 1
                continue
            payload = download_weather_csv(station.station_id, period_start, period_end)
            records = parse_weather_csv(payload, station.station_id)
            if not records:
                raise DataError(
                    f"JMA observation has no rows for {station.station_name} in {year}."
                )
            save_raw_snapshot(
                target,
                payload,
                metadata={
                    "provider": "Japan Meteorological Agency (JMA)",
                    "dataset": "weather_observation_hour",
                    "source_url": JMA_OBSERVATION_URL,
                    "method": "POST",
                    "period_start": period_start,
                    "period_end": period_end,
                    "area_id": station.area_id,
                    "station_id": station.station_id,
                    "station_name": station.station_name,
                    "encoding": "cp932",
                    "grain": "観測所・観測終了時刻",
                    "definition": "気温、平均風速、日照時間、全天日射量と品質情報",
                    "purpose": "需要、太陽光・風力変動と価格の事後関係をエリア別に記述する",
                    "row_count": len(records),
                },
            )
            completed += 1
            logger.info(
                "Saved JMA observations: station=%s, year=%d, rows=%d",
                station.station_name,
                year,
                len(records),
            )
    return completed
