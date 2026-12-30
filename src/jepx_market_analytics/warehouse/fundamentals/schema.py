"""Define Silver table contracts for public fundamentals."""

from __future__ import annotations

import duckdb


def create_fundamentals_schema(connection: duckdb.DuckDBPyConnection) -> None:
    """Add four atomic data tables while preserving the existing schema."""
    query_demand = """
        CREATE TABLE silver.area_demand_hour (
            delivery_start TIMESTAMPTZ NOT NULL
            , delivery_end TIMESTAMPTZ NOT NULL
            , area_id VARCHAR NOT NULL
            , demand_mwh DOUBLE NOT NULL CHECK (demand_mwh >= 0.0)
            , downloaded_at TIMESTAMPTZ NOT NULL
            , source_snapshot_id VARCHAR NOT NULL
            , PRIMARY KEY (delivery_start, area_id)
        )
        ;
    """
    query_generation = """
        CREATE TABLE silver.unit_generation_interval (
            delivery_start TIMESTAMPTZ NOT NULL
            , delivery_end TIMESTAMPTZ NOT NULL
            , slot SMALLINT NOT NULL CHECK (slot BETWEEN 1 AND 48)
            , plant_code VARCHAR NOT NULL
            , area_name VARCHAR NOT NULL
            , plant_name VARCHAR NOT NULL
            , unit_name VARCHAR NOT NULL
            , fuel_type VARCHAR NOT NULL
            , generation_mwh DOUBLE CHECK (generation_mwh >= 0.0)
            , source_updated_at TIMESTAMPTZ NOT NULL
            , downloaded_at TIMESTAMPTZ NOT NULL
            , source_snapshot_id VARCHAR NOT NULL
            , PRIMARY KEY (delivery_start, plant_code, plant_name, unit_name)
        )
        ;
    """
    query_fuel_import = """
        CREATE TABLE silver.fuel_import_month (
            month_start DATE NOT NULL
            , commodity_code VARCHAR NOT NULL
            , fuel_id VARCHAR NOT NULL
            , quantity_unit VARCHAR NOT NULL
            , quantity DOUBLE NOT NULL CHECK (quantity > 0.0)
            , value_jpy DOUBLE NOT NULL CHECK (value_jpy > 0.0)
            , unit_value_jpy_per_unit DOUBLE NOT NULL CHECK (unit_value_jpy_per_unit > 0.0)
            , downloaded_at TIMESTAMPTZ NOT NULL
            , source_snapshot_id VARCHAR NOT NULL
            , PRIMARY KEY (month_start, commodity_code)
        )
        ;
    """
    query_weather = """
        CREATE TABLE silver.weather_observation_hour (
            observed_at TIMESTAMPTZ NOT NULL
            , station_id VARCHAR NOT NULL
            , area_id VARCHAR NOT NULL
            , temperature_c DOUBLE
            , wind_speed_mps DOUBLE
            , sunshine_hours DOUBLE
            , solar_radiation_mj_m2 DOUBLE
            , temperature_quality SMALLINT
            , wind_speed_quality SMALLINT
            , sunshine_quality SMALLINT
            , solar_radiation_quality SMALLINT
            , downloaded_at TIMESTAMPTZ NOT NULL
            , source_snapshot_id VARCHAR NOT NULL
            , PRIMARY KEY (observed_at, station_id)
        )
        ;
    """
    connection.execute(query_demand)
    connection.execute(query_generation)
    connection.execute(query_weather)
    connection.execute(query_fuel_import)
