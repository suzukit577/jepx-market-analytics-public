"""Aggregate five-minute OCCTO readings into JEPX half-hour delivery slots."""

from __future__ import annotations

from pathlib import Path

import duckdb


def create_interconnector_views(path: Path) -> None:
    """Summarize scheduled utilization separately from actual flow diagnostics."""
    query = """
        CREATE VIEW gold.interconnector_market_interval AS
        WITH selected_direction AS (
            SELECT
                market_interval_start
                , interconnector_code
                , interconnector_name
                , actual_flow_mw
                , CASE
                    WHEN forward_planned_flow_mw IS NULL THEN reverse_planned_flow_mw
                    WHEN reverse_planned_flow_mw IS NULL THEN forward_planned_flow_mw
                    WHEN forward_planned_flow_mw * reverse_planned_flow_mw < 0.0 THEN NULL
                    WHEN forward_planned_flow_mw >= 0.0 THEN forward_planned_flow_mw
                    ELSE reverse_planned_flow_mw
                END AS planned_flow_mw
                , CASE
                    WHEN forward_planned_flow_mw * reverse_planned_flow_mw < 0.0 THEN TRUE
                    ELSE FALSE
                END AS planned_direction_conflict
                , CASE
                    WHEN forward_planned_flow_mw IS NULL
                        AND reverse_planned_flow_mw < 0.0
                        THEN reverse_available_capacity_mw
                    WHEN reverse_planned_flow_mw IS NULL
                        AND forward_planned_flow_mw >= 0.0
                        THEN forward_available_capacity_mw
                    WHEN forward_planned_flow_mw * reverse_planned_flow_mw < 0.0 THEN NULL
                    WHEN forward_planned_flow_mw >= 0.0 THEN forward_available_capacity_mw
                    ELSE reverse_available_capacity_mw
                END AS directional_available_capacity_mw
                , CASE
                    WHEN actual_flow_mw >= 0.0 AND forward_operating_capacity_mw > 0.0
                        THEN forward_operating_capacity_mw
                    WHEN actual_flow_mw < 0.0 AND reverse_operating_capacity_mw < 0.0
                        THEN abs(reverse_operating_capacity_mw)
                    ELSE NULL
                END AS actual_directional_capacity_mw
            FROM
                silver.interconnector_flow_interval
        )
        , directional_values AS (
            SELECT
                market_interval_start
                , interconnector_code
                , interconnector_name
                , actual_flow_mw
                , planned_flow_mw
                , planned_direction_conflict
                , abs(planned_flow_mw + directional_available_capacity_mw)
                    AS planned_allocatable_capacity_mw
                , actual_directional_capacity_mw
            FROM
                selected_direction
        )
        SELECT
            market_interval_start
            , CAST(timezone('Asia/Tokyo', market_interval_start) AS DATE) AS delivery_date
            , interconnector_code
            , interconnector_name
            , count(*) AS observation_count
            , count(actual_flow_mw) AS actual_flow_count
            , count(planned_flow_mw) AS planned_flow_count
            , count(planned_allocatable_capacity_mw) AS planned_capacity_count
            , count(*) FILTER (WHERE planned_direction_conflict)
                AS planned_direction_conflict_count
            , avg(actual_flow_mw) AS average_actual_flow_mw
            , min(actual_flow_mw) AS minimum_actual_flow_mw
            , max(actual_flow_mw) AS maximum_actual_flow_mw
            , avg(abs(actual_flow_mw)) AS average_absolute_flow_mw
            , avg(planned_flow_mw) AS average_planned_flow_mw
            , avg(abs(planned_flow_mw)) AS average_absolute_planned_flow_mw
            , avg(planned_allocatable_capacity_mw)
                AS average_planned_allocatable_capacity_mw
            , avg(abs(planned_flow_mw) / nullif(planned_allocatable_capacity_mw, 0.0))
                AS average_planned_utilization
            , max(abs(planned_flow_mw) / nullif(planned_allocatable_capacity_mw, 0.0))
                AS maximum_planned_utilization
            , avg(abs(actual_flow_mw) / actual_directional_capacity_mw)
                AS average_actual_to_capacity_ratio
            , max(abs(actual_flow_mw) / actual_directional_capacity_mw)
                AS maximum_actual_to_capacity_ratio
        FROM
            directional_values
        GROUP BY
            market_interval_start
            , interconnector_code
            , interconnector_name
        ;
    """
    with duckdb.connect(str(path)) as connection:
        # Add residual capacity after margins to scheduled flow to recover capacity available to the
        # market.
        connection.execute(query)
