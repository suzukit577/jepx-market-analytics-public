"""Convert normalized fundamentals records into Silver insert rows."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import duckdb

from jepx_market_analytics.data.area_demand import AreaDemandHour
from jepx_market_analytics.data.fuel_import import FuelImportMonth
from jepx_market_analytics.data.unit_generation import UnitGenerationInterval
from jepx_market_analytics.data.weather import WeatherObservationHour


def _demand_rows(
    records: Sequence[AreaDemandHour], downloaded_at: datetime, snapshot_id: str
) -> list[tuple[object, ...]]:
    """Map demand records to Silver INSERT column order."""
    return [
        (
            row.delivery_start,
            row.delivery_end,
            row.area_id,
            row.demand_mwh,
            downloaded_at,
            snapshot_id,
        )
        for row in records
    ]


def _generation_rows(
    records: Sequence[UnitGenerationInterval], downloaded_at: datetime, snapshot_id: str
) -> list[tuple[object, ...]]:
    """Map generation records to Silver INSERT order preserving missing values."""
    return [
        (
            row.delivery_start,
            row.delivery_end,
            row.slot,
            row.plant_code,
            row.area_name,
            row.plant_name,
            row.unit_name,
            row.fuel_type,
            row.generation_mwh,
            row.source_updated_at,
            downloaded_at,
            snapshot_id,
        )
        for row in records
    ]


def _weather_rows(
    records: Sequence[WeatherObservationHour], area_id: str, snapshot_id: str
) -> list[tuple[object, ...]]:
    """Pair weather values and quality codes in one observation row."""
    return [
        (
            row.observed_at,
            row.station_id,
            area_id,
            row.temperature_c,
            row.wind_speed_mps,
            row.sunshine_hours,
            row.solar_radiation_mj_m2,
            row.temperature_quality,
            row.wind_speed_quality,
            row.sunshine_quality,
            row.solar_radiation_quality,
            row.downloaded_at,
            snapshot_id,
        )
        for row in records
    ]


def _fuel_import_rows(
    records: Sequence[FuelImportMonth], downloaded_at: datetime, snapshot_id: str
) -> list[tuple[object, ...]]:
    """Map fuel imports to Silver INSERT column order."""
    return [
        (
            row.month_start,
            row.commodity_code,
            row.fuel_id,
            row.quantity_unit,
            row.quantity,
            row.value_jpy,
            row.unit_value_jpy_per_unit,
            downloaded_at,
            snapshot_id,
        )
        for row in records
    ]


def _insert_generation_file(
    connection: duckdb.DuckDBPyConnection,
    path: Path,
    downloaded_at: datetime,
    snapshot_id: str,
) -> None:
    """Reshape wide 48-slot CSVs in DuckDB to avoid inserting many Python rows."""
    query = """
        INSERT INTO silver.unit_generation_interval (
            delivery_start
            , delivery_end
            , slot
            , plant_code
            , area_name
            , plant_name
            , unit_name
            , fuel_type
            , generation_mwh
            , source_updated_at
            , downloaded_at
            , source_snapshot_id
        )
        WITH unpivoted AS (
            UNPIVOT read_csv(?, header = true, all_varchar = true)
            ON COLUMNS(
                * EXCLUDE (
                    "発電所コード"
                    , "エリア"
                    , "発電所名"
                    , "ユニット名"
                    , "発電方式・燃種"
                    , "対象日"
                    , "日量[kWh]"
                    , "更新日時"
                )
            )
            INTO NAME interval_name VALUE generation_kwh
        )
        , typed AS (
            SELECT
                "発電所コード"
                , "エリア"
                , "発電所名"
                , "ユニット名"
                , "発電方式・燃種"
                , "対象日"
                , "更新日時"
                , interval_name
                , generation_kwh
                , CAST(
                    (
                        CAST(substr(interval_name, 1, 2) AS INTEGER) * 60
                        + CAST(substr(interval_name, 4, 2) AS INTEGER)
                    ) / 30
                    AS SMALLINT
                ) AS slot
            FROM
                unpivoted
        )
        SELECT
            timezone('Asia/Tokyo', strptime("対象日", '%Y/%m/%d'))
                + (slot - 1) * INTERVAL 30 MINUTE AS delivery_start
            , timezone('Asia/Tokyo', strptime("対象日", '%Y/%m/%d'))
                + slot * INTERVAL 30 MINUTE AS delivery_end
            , slot
            , trim("発電所コード") AS plant_code
            , trim("エリア") AS area_name
            , trim("発電所名") AS plant_name
            , trim("ユニット名") AS unit_name
            , trim("発電方式・燃種") AS fuel_type
            , try_cast(nullif(trim(generation_kwh), '') AS DOUBLE) / 1000.0 AS generation_mwh
            , timezone(
                'Asia/Tokyo'
                , strptime("更新日時", '%Y/%m/%d %H:%M:%S')
            ) AS source_updated_at
            , ? AS downloaded_at
            , ? AS source_snapshot_id
        FROM
            typed
        ;
    """
    connection.execute(query, (str(path), downloaded_at, snapshot_id))
