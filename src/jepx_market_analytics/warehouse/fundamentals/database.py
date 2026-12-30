"""Load validated raw fundamentals snapshots into Silver."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

from jepx_market_analytics.data.area_demand import parse_area_demand_csv
from jepx_market_analytics.data.fuel_import import parse_fuel_import_csv
from jepx_market_analytics.data.unit_generation import parse_unit_generation_csv
from jepx_market_analytics.data.weather import parse_weather_csv
from jepx_market_analytics.warehouse.fundamentals.manifest import (
    _downloaded_at,
    _insert_snapshot,
    _manifest,
)
from jepx_market_analytics.warehouse.fundamentals.records import (
    _demand_rows,
    _fuel_import_rows,
    _insert_generation_file,
    _weather_rows,
)
from jepx_market_analytics.warehouse.fundamentals.schema import create_fundamentals_schema


def append_fundamentals(
    database: Path,
    demand_dir: Path,
    generation_dir: Path,
    weather_dir: Path,
    fuel_import_dir: Path,
    weather_station_id: str,
    weather_area_id: str,
) -> list[dict[str, Any]]:
    """Validate all raw snapshots, append to Silver and summarize input versions."""
    inputs: list[dict[str, Any]] = []
    # Update Bronze versions and Silver records on the same connection to maintain provenance.
    with duckdb.connect(str(database)) as connection:
        create_fundamentals_schema(connection)
        query_demand = """
            INSERT INTO silver.area_demand_hour (
                delivery_start
                , delivery_end
                , area_id
                , demand_mwh
                , downloaded_at
                , source_snapshot_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ;
        """
        for path in sorted(demand_dir.glob("occto-demand-*.csv")):
            manifest = _manifest(path)
            demand_records = parse_area_demand_csv(path.read_bytes())
            snapshot_id = _insert_snapshot(connection, path, manifest, len(demand_records))
            connection.executemany(
                query_demand,
                _demand_rows(demand_records, _downloaded_at(manifest, path), snapshot_id),
            )
            inputs.append({"snapshot_id": snapshot_id, "rows": len(demand_records), **manifest})

        for path in sorted(generation_dir.glob("occto-generation-*.csv")):
            manifest = _manifest(path)
            # Validate schemas, ranges and times in Python and perform bulk conversion in DuckDB.
            generation_records = parse_unit_generation_csv(path.read_bytes())
            snapshot_id = _insert_snapshot(connection, path, manifest, len(generation_records))
            _insert_generation_file(connection, path, _downloaded_at(manifest, path), snapshot_id)
            inputs.append({"snapshot_id": snapshot_id, "rows": len(generation_records), **manifest})

        query_weather = """
            INSERT INTO silver.weather_observation_hour (
                observed_at
                , station_id
                , area_id
                , temperature_c
                , wind_speed_mps
                , sunshine_hours
                , solar_radiation_mj_m2
                , temperature_quality
                , wind_speed_quality
                , sunshine_quality
                , solar_radiation_quality
                , downloaded_at
                , source_snapshot_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ;
        """
        for path in sorted(weather_dir.glob("jma-weather-*.csv")):
            manifest = _manifest(path)
            weather_records = parse_weather_csv(path.read_bytes(), weather_station_id)
            snapshot_id = _insert_snapshot(connection, path, manifest, len(weather_records))
            connection.executemany(
                query_weather, _weather_rows(weather_records, weather_area_id, snapshot_id)
            )
            inputs.append({"snapshot_id": snapshot_id, "rows": len(weather_records), **manifest})

        query_fuel_import = """
            INSERT INTO silver.fuel_import_month (
                month_start
                , commodity_code
                , fuel_id
                , quantity_unit
                , quantity
                , value_jpy
                , unit_value_jpy_per_unit
                , downloaded_at
                , source_snapshot_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ;
        """
        for path in sorted(fuel_import_dir.glob("estat-fuel-import-*.csv")):
            manifest = _manifest(path)
            fuel_records = parse_fuel_import_csv(path.read_bytes())
            snapshot_id = _insert_snapshot(connection, path, manifest, len(fuel_records))
            connection.executemany(
                query_fuel_import,
                _fuel_import_rows(fuel_records, _downloaded_at(manifest, path), snapshot_id),
            )
            inputs.append({"snapshot_id": snapshot_id, "rows": len(fuel_records), **manifest})

    # Fail on empty runs to avoid reporting an update to an unchanged database.
    if not inputs:
        raise ValueError("No fundamentals Raw snapshots were found.")
    return inputs
