"""Check market DuckDB layers, referential integrity and aggregate counts."""

from pathlib import Path

import duckdb

from tests.interconnector_assertions import assert_interconnector_market_state


def assert_market_database_contents(database: Path) -> None:
    """Verify core storage contracts for a DuckDB built from synthetic inputs."""
    query_snapshot_count = """
        SELECT
            count(*)
        FROM
            bronze.source_snapshot
        ;
    """
    query_interval_count = """
        SELECT
            count(*)
        FROM
            silver.market_interval
        ;
    """
    query_sensitivity_counts = """
        SELECT
            (
                SELECT
                    count(*)
                FROM
                    silver.price_sensitivity_interval
            )
            , (
                SELECT
                    count(*)
                FROM
                    gold.price_sensitivity
            )
            , (
                SELECT
                    count(*)
                FROM
                    gold.daily_price_sensitivity
            )
        ;
    """
    query_outage_counts = """
        SELECT
            (
                SELECT
                    count(*)
                FROM
                    silver.unit_outage_event
            )
            , (
                SELECT
                    count(*)
                FROM
                    gold.latest_unit_outage_event
            )
        ;
    """
    query_reference_counts = """
        SELECT
            (SELECT count(*) FROM reference.interconnector_boundary)
            , (SELECT count(*) FROM reference.interconnector_boundary_area)
            , (SELECT count(*) FROM reference.interconnector_market_parameter)
        ;
    """
    query_assumption = """
        SELECT
            DISTINCT availability_basis
        FROM
            silver.market_interval
        ;
    """
    query_gold_counts = """
        SELECT
            (
                SELECT
                    count(*)
                FROM
                    gold.daily_market
            )
            , (
                SELECT
                    count(*)
                FROM
                    gold.daily_outage_start
            )
        ;
    """
    query_area_energy_counts = """
        SELECT
            (
                SELECT
                    count(*)
                FROM
                    silver.area_energy_interval
            )
            , (
                SELECT
                    count(*)
                FROM
                    gold.daily_area_energy
            )
            , (
                SELECT
                    count(*)
                FROM
                    silver.area_energy_interval
                WHERE
                    available_at IS NOT NULL
            )
        ;
    """
    query_orphan_count = """
        SELECT
            (
                SELECT
                    count(*)
                FROM
                    silver.market_interval AS market
                LEFT JOIN
                    bronze.source_snapshot AS source
                ON
                    market.source_snapshot_id = source.snapshot_id
                WHERE
                    source.snapshot_id IS NULL
            )
            , (
                SELECT
                    count(*)
                FROM
                    silver.area_energy_interval AS area_energy
                LEFT JOIN
                    bronze.source_snapshot AS source
                ON
                    area_energy.source_snapshot_id = source.snapshot_id
                WHERE
                    source.snapshot_id IS NULL
            )
            , (
                SELECT
                    count(*)
                FROM
                    silver.price_sensitivity_interval AS sensitivity
                LEFT JOIN
                    bronze.source_snapshot AS source
                ON
                    sensitivity.source_snapshot_id = source.snapshot_id
                WHERE
                    source.snapshot_id IS NULL
            )
            , (
                SELECT
                    count(*)
                FROM
                    silver.interconnector_flow_interval AS flow
                LEFT JOIN
                    bronze.source_snapshot AS source
                ON
                    flow.source_snapshot_id = source.snapshot_id
                WHERE
                    source.snapshot_id IS NULL
            )
        ;
    """
    with duckdb.connect(str(database), read_only=True) as connection:
        snapshot_count = connection.execute(query_snapshot_count).fetchone()
        interval_count = connection.execute(query_interval_count).fetchone()
        sensitivity_counts = connection.execute(query_sensitivity_counts).fetchone()
        outage_counts = connection.execute(query_outage_counts).fetchone()
        reference_counts = connection.execute(query_reference_counts).fetchone()
        assumption = connection.execute(query_assumption).fetchone()
        gold_counts = connection.execute(query_gold_counts).fetchone()
        area_energy_counts = connection.execute(query_area_energy_counts).fetchone()
        orphan_count = connection.execute(query_orphan_count).fetchone()

    # Check for missing results before accessing values because DuckDB types allow absence.
    assert snapshot_count is not None and snapshot_count[0] == 5
    assert interval_count is not None and interval_count[0] == 366 * 48
    assert sensitivity_counts == (366 * 48, 366 * 48, 366)
    assert outage_counts == (4, 3)
    assert reference_counts == (13, 29, 1)
    assert assumption is not None and assumption[0] == "assumed_delivery_day_start"
    assert gold_counts == (366, 3)
    assert area_energy_counts == (29 * 3 * 48, 29 * 3, 0)
    assert orphan_count == (0, 0, 0, 0)
    assert_interconnector_market_state(database)
