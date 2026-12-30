"""Check that congestion group summaries preserve the eligible population."""

from pathlib import Path

import duckdb

from jepx_market_analytics.warehouse.interconnector.state_metrics import (
    summarize_interconnector_market_state,
)


def test_capacity_unavailable_rows_are_reported_separately(tmp_path: Path) -> None:
    """Count zero capacity as a distinct state so congestion summaries retain those observations."""
    database = tmp_path / "market.duckdb"
    query = """
        CREATE SCHEMA gold;
        CREATE TABLE gold.interconnector_market_state (
            delivery_date DATE
            , interconnector_code VARCHAR
            , boundary_label VARCHAR
            , boundary_kind VARCHAR
            , actual_flow_count INTEGER
            , boundary_price_homogeneous BOOLEAN
            , is_analysis_eligible BOOLEAN
            , congestion_state VARCHAR
            , is_congested BOOLEAN
            , is_price_separated BOOLEAN
            , average_planned_utilization DOUBLE
            , maximum_planned_utilization DOUBLE
            , direction_aligned_price_spread_yen_per_kwh DOUBLE
            , max_abs_1000_mw_response_yen_per_kwh DOUBLE
        );
    """
    query_insert = """
        INSERT INTO gold.interconnector_market_state (
            delivery_date
            , interconnector_code
            , boundary_label
            , boundary_kind
            , actual_flow_count
            , boundary_price_homogeneous
            , is_analysis_eligible
            , congestion_state
            , is_congested
            , is_price_separated
            , average_planned_utilization
            , maximum_planned_utilization
            , direction_aligned_price_spread_yen_per_kwh
            , max_abs_1000_mw_response_yen_per_kwh
        ) VALUES
            ('2026-01-01', '01', '境界', 'interconnector', 1, TRUE, TRUE,
                'congested', TRUE, TRUE, 1.0, 1.0, 2.0, 0.5)
            , ('2026-01-01', '01', '境界', 'interconnector', 1, TRUE, TRUE,
                'uncongested', FALSE, FALSE, 0.5, 0.5, 0.0, 0.4)
            , ('2026-01-01', '01', '境界', 'interconnector', 1, TRUE, TRUE,
                'capacity_unavailable', NULL, TRUE, NULL, NULL, NULL, 0.6)
        ;
    """
    with duckdb.connect(str(database)) as connection:
        connection.execute(query)
        connection.execute(query_insert)

    summary, boundaries = summarize_interconnector_market_state(database)

    assert summary.analysis_eligible_rows == 3
    assert summary.congestion_classified_rows == 2
    assert summary.capacity_unavailable_rows == 1
    assert summary.capacity_unavailable_and_price_separated_rows == 1
    assert summary.congested_rows == 1
    assert summary.price_separated_rows == 2
    assert summary.congested_price_separation_rate == 1.0
    assert summary.uncongested_price_separation_rate == 0.0
    assert boundaries[0].congestion_classified_rows == 2
    assert boundaries[0].capacity_unavailable_rows == 1
    assert boundaries[0].congestion_rate == 0.5
