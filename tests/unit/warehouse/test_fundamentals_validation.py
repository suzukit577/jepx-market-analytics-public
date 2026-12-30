"""Verify calendar boundaries in fundamentals warehouse checks."""

from datetime import datetime, timedelta
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo

import duckdb

from jepx_market_analytics.warehouse.fundamentals.validation import inspect_fundamentals


def test_completeness_groups_timestamptz_by_tokyo_delivery_date(tmp_path: Path) -> None:
    """Count 24 hours and 48 slots per JST day even in UTC DuckDB sessions."""
    database = tmp_path / "fundamentals.duckdb"
    jst = ZoneInfo("Asia/Tokyo")
    start = datetime(2026, 1, 1, tzinfo=jst)
    query_setup = """
        SET TimeZone = 'UTC';
        CREATE SCHEMA bronze;
        CREATE SCHEMA silver;
        CREATE SCHEMA gold;
        CREATE TABLE bronze.source_snapshot (snapshot_id VARCHAR);
        CREATE TABLE silver.area_demand_hour (
            delivery_start TIMESTAMPTZ,
            area_id VARCHAR,
            source_snapshot_id VARCHAR
        );
        CREATE TABLE silver.unit_generation_interval (
            delivery_start TIMESTAMPTZ,
            slot INTEGER,
            plant_code VARCHAR,
            plant_name VARCHAR,
            unit_name VARCHAR,
            source_snapshot_id VARCHAR
        );
        CREATE TABLE silver.weather_observation_hour (source_snapshot_id VARCHAR);
        CREATE TABLE silver.fuel_import_month (source_snapshot_id VARCHAR);
        INSERT INTO bronze.source_snapshot (snapshot_id) VALUES ('source');
        INSERT INTO silver.weather_observation_hour (source_snapshot_id) VALUES ('source');
        INSERT INTO silver.fuel_import_month (source_snapshot_id) VALUES ('source');
        CREATE VIEW gold.area_generation_mix_interval AS SELECT 1 AS value;
        CREATE VIEW gold.area_fundamentals_interval AS
            SELECT 'tokyo' AS area_id, 1.0 AS demand_mwh_per_hour;
        CREATE VIEW gold.daily_area_fundamentals AS SELECT 1 AS value;
        CREATE VIEW gold.monthly_fuel_market AS SELECT 1 AS value;
    """
    query_insert_demand = """
        INSERT INTO silver.area_demand_hour (
            delivery_start,
            area_id,
            source_snapshot_id
        ) VALUES (?, 'tokyo', 'source');
    """
    query_insert_generation = """
        INSERT INTO silver.unit_generation_interval (
            delivery_start,
            slot,
            plant_code,
            plant_name,
            unit_name,
            source_snapshot_id
        )
        VALUES (?, ?, 'plant', '発電所', '1号', 'source');
    """
    with duckdb.connect(str(database)) as connection:
        connection.execute(query_setup)
        connection.executemany(
            query_insert_demand,
            [(start + timedelta(hours=hour),) for hour in range(24)],
        )
        connection.executemany(
            query_insert_generation,
            [(start + timedelta(minutes=30 * slot), slot + 1) for slot in range(48)],
        )

    result = inspect_fundamentals(database)
    rows = cast(list[dict[str, object]], result["checks"])
    checks = {str(row["name"]): row for row in rows}

    assert checks["complete_demand_days"]["observed"] == 0
    assert checks["complete_generation_units"]["observed"] == 0
    assert result["passed"] is True
