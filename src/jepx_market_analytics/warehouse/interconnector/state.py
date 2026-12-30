"""Align scheduled interconnector utilization and JEPX area spreads at the same granularity."""

from __future__ import annotations

from pathlib import Path

import duckdb


def create_interconnector_market_state(
    path: Path,
    basis_tolerance_yen_per_kwh: float,
    congestion_threshold: float,
) -> None:
    """Create half-hour views with consistent directions for spreads, congestion and sensitivity."""
    query_begin = "BEGIN TRANSACTION;"
    query_commit = "COMMIT;"
    query_rollback = "ROLLBACK;"
    query_create_parameter = """
        CREATE TABLE reference.interconnector_market_parameter (
            basis_tolerance_yen_per_kwh DOUBLE NOT NULL
            , congestion_threshold DOUBLE NOT NULL
        )
        ;
    """
    query_insert_parameter = """
        INSERT INTO
            reference.interconnector_market_parameter (
                basis_tolerance_yen_per_kwh
                , congestion_threshold
            )
        VALUES
            (?, ?)
        ;
    """
    query_market_state = """
        CREATE VIEW gold.interconnector_market_state AS
        WITH boundary_price AS (
            SELECT
                price.delivery_start
                , area.interconnector_code
                , count(price.area_id) FILTER (WHERE area.boundary_side = 'source')
                    AS source_price_count
                , count(price.area_id) FILTER (WHERE area.boundary_side = 'sink')
                    AS sink_price_count
                , min(price.area_price_yen_per_kwh)
                    FILTER (WHERE area.boundary_side = 'source') AS source_min_price
                , max(price.area_price_yen_per_kwh)
                    FILTER (WHERE area.boundary_side = 'source') AS source_max_price
                , avg(price.area_price_yen_per_kwh)
                    FILTER (WHERE area.boundary_side = 'source') AS source_mean_price
                , min(price.area_price_yen_per_kwh)
                    FILTER (WHERE area.boundary_side = 'sink') AS sink_min_price
                , max(price.area_price_yen_per_kwh)
                    FILTER (WHERE area.boundary_side = 'sink') AS sink_max_price
                , avg(price.area_price_yen_per_kwh)
                    FILTER (WHERE area.boundary_side = 'sink') AS sink_mean_price
            FROM
                gold.area_price AS price
            INNER JOIN
                reference.interconnector_boundary_area AS area
            ON
                price.area_id = area.area_id
            GROUP BY
                price.delivery_start
                , area.interconnector_code
        )
        , priced_boundary AS (
            SELECT
                boundary_price.delivery_start
                , boundary_price.interconnector_code
                , boundary_price.source_price_count = boundary.forward_source_area_count
                    AND boundary_price.sink_price_count = boundary.forward_sink_area_count
                    AND boundary_price.source_max_price - boundary_price.source_min_price
                        <= parameter.basis_tolerance_yen_per_kwh
                    AND boundary_price.sink_max_price - boundary_price.sink_min_price
                        <= parameter.basis_tolerance_yen_per_kwh
                    AS boundary_price_homogeneous
                , boundary_price.source_mean_price AS forward_source_price_yen_per_kwh
                , boundary_price.sink_mean_price AS forward_sink_price_yen_per_kwh
            FROM
                boundary_price
            INNER JOIN
                reference.interconnector_boundary AS boundary
            ON
                boundary_price.interconnector_code = boundary.interconnector_code
            CROSS JOIN
                reference.interconnector_market_parameter AS parameter
        )
        SELECT
            flow.market_interval_start
            , flow.delivery_date
            , flow.interconnector_code
            , flow.interconnector_name
            , boundary.boundary_label
            , boundary.boundary_kind
            , flow.observation_count
            , flow.actual_flow_count
            , flow.planned_flow_count
            , flow.planned_capacity_count
            , flow.average_actual_flow_mw
            , flow.average_planned_flow_mw
            , flow.average_planned_allocatable_capacity_mw
            , flow.average_planned_utilization
            , flow.maximum_planned_utilization
            , flow.average_actual_to_capacity_ratio
            , flow.maximum_actual_to_capacity_ratio
            , CASE
                WHEN flow.average_planned_flow_mw > 0.0 THEN 'forward'
                WHEN flow.average_planned_flow_mw < 0.0 THEN 'reverse'
                ELSE 'zero'
            END AS planned_flow_direction
            , CASE
                WHEN flow.maximum_planned_utilization >= parameter.congestion_threshold
                    THEN 'congested'
                WHEN flow.maximum_planned_utilization IS NOT NULL THEN 'uncongested'
                WHEN flow.average_planned_allocatable_capacity_mw = 0.0
                    THEN 'capacity_unavailable'
                ELSE 'unclassified'
            END AS congestion_state
            , priced.boundary_price_homogeneous
            , CASE WHEN priced.boundary_price_homogeneous
                THEN priced.forward_source_price_yen_per_kwh ELSE NULL
                END AS forward_source_price_yen_per_kwh
            , CASE WHEN priced.boundary_price_homogeneous
                THEN priced.forward_sink_price_yen_per_kwh ELSE NULL
                END AS forward_sink_price_yen_per_kwh
            , CASE WHEN priced.boundary_price_homogeneous
                THEN priced.forward_sink_price_yen_per_kwh
                    - priced.forward_source_price_yen_per_kwh ELSE NULL
                END AS forward_price_spread_yen_per_kwh
            , CASE
                WHEN NOT priced.boundary_price_homogeneous THEN NULL
                WHEN flow.average_planned_flow_mw > 0.0
                    THEN priced.forward_sink_price_yen_per_kwh
                        - priced.forward_source_price_yen_per_kwh
                WHEN flow.average_planned_flow_mw < 0.0
                    THEN priced.forward_source_price_yen_per_kwh
                        - priced.forward_sink_price_yen_per_kwh
                ELSE NULL
                END AS direction_aligned_price_spread_yen_per_kwh
            , flow.maximum_planned_utilization >= parameter.congestion_threshold
                AS is_congested
            , CASE WHEN priced.boundary_price_homogeneous
                THEN abs(priced.forward_sink_price_yen_per_kwh
                    - priced.forward_source_price_yen_per_kwh)
                    > parameter.basis_tolerance_yen_per_kwh ELSE NULL
                END AS is_price_separated
            , flow.actual_flow_count > 0
                AND flow.planned_flow_count > 0
                AND flow.planned_capacity_count > 0
                AND priced.boundary_price_homogeneous AS is_analysis_eligible
            , sensitivity.system_price_yen_per_kwh
            , sensitivity.sell_1000_change_yen_per_kwh
            , sensitivity.buy_1000_change_yen_per_kwh
            , greatest(
                abs(sensitivity.sell_1000_change_yen_per_kwh)
                , abs(sensitivity.buy_1000_change_yen_per_kwh)
            ) AS max_abs_1000_mw_response_yen_per_kwh
        FROM
            gold.interconnector_market_interval AS flow
        INNER JOIN
            reference.interconnector_boundary AS boundary
        ON
            flow.interconnector_code = boundary.interconnector_code
        INNER JOIN
            priced_boundary AS priced
        ON
            flow.market_interval_start = priced.delivery_start
            AND flow.interconnector_code = priced.interconnector_code
        CROSS JOIN
            reference.interconnector_market_parameter AS parameter
        LEFT JOIN
            gold.price_sensitivity AS sensitivity
        ON
            flow.market_interval_start = sensitivity.delivery_start
        ;
    """
    with duckdb.connect(str(path)) as connection:
        try:
            # Create settings and both views together to keep thresholds consistent.
            connection.execute(query_begin)
            connection.execute(query_create_parameter)
            connection.execute(
                query_insert_parameter,
                (basis_tolerance_yen_per_kwh, congestion_threshold),
            )
            connection.execute(query_market_state)
            connection.execute(query_commit)
        except Exception:
            connection.execute(query_rollback)
            raise
