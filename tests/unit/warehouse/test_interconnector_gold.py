"""Check interconnector direction selection and scheduled capacity utilization."""

from pathlib import Path

import duckdb
import pytest

from jepx_market_analytics.warehouse.interconnector.gold import create_interconnector_views


def test_uses_planned_direction_and_available_capacity(tmp_path: Path) -> None:
    """Select forward or reverse scheduled flow and exclude sign conflicts from utilization."""
    database = tmp_path / "market.duckdb"
    query_create_schema = "CREATE SCHEMA silver;"
    query_create_gold = "CREATE SCHEMA gold;"
    query_create_table = """
        CREATE TABLE silver.interconnector_flow_interval (
            market_interval_start TIMESTAMPTZ NOT NULL
            , interconnector_code VARCHAR NOT NULL
            , interconnector_name VARCHAR NOT NULL
            , actual_flow_mw DOUBLE
            , forward_operating_capacity_mw DOUBLE
            , reverse_operating_capacity_mw DOUBLE
            , forward_planned_flow_mw DOUBLE
            , reverse_planned_flow_mw DOUBLE
            , forward_available_capacity_mw DOUBLE
            , reverse_available_capacity_mw DOUBLE
        )
        ;
    """
    query_insert = """
        INSERT INTO
            silver.interconnector_flow_interval (
                market_interval_start
                , interconnector_code
                , interconnector_name
                , actual_flow_mw
                , forward_operating_capacity_mw
                , reverse_operating_capacity_mw
                , forward_planned_flow_mw
                , reverse_planned_flow_mw
                , forward_available_capacity_mw
                , reverse_available_capacity_mw
            )
        VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ;
    """
    timestamp = "2026-01-01T00:00:00+09:00"
    rows = (
        (timestamp, "01", "境界", 480.0, 1000.0, -900.0, 500.0, 500.0, 400.0, -1400.0),
        (timestamp, "01", "境界", -190.0, 1000.0, -900.0, -200.0, -200.0, 1200.0, -300.0),
        (timestamp, "01", "境界", 0.0, 1000.0, -900.0, 100.0, -100.0, 900.0, -800.0),
    )
    with duckdb.connect(str(database)) as connection:
        connection.execute(query_create_schema)
        connection.execute(query_create_gold)
        connection.execute(query_create_table)
        connection.executemany(query_insert, rows)
    create_interconnector_views(database)

    query_result = """
        SELECT
            observation_count
            , planned_flow_count
            , planned_capacity_count
            , planned_direction_conflict_count
            , average_planned_utilization
            , maximum_planned_utilization
            , delivery_date
        FROM
            gold.interconnector_market_interval
        ;
    """
    with duckdb.connect(str(database), read_only=True) as connection:
        result = connection.execute(query_result).fetchone()
    assert result is not None
    assert result[:4] == (3, 2, 2, 1)
    assert result[4] == pytest.approx(((500.0 / 900.0) + (200.0 / 500.0)) / 2.0)
    assert result[5] == pytest.approx(500.0 / 900.0)
    assert str(result[6]) == "2026-01-01"
