"""Check market state storage using synthetic OCCTO records."""

from pathlib import Path

import duckdb


def assert_interconnector_market_state(database: Path) -> None:
    """
    Check counts for five-minute records, half-hour aggregates and market states and verify
    utilization semantics.
    """
    query_counts = """
        SELECT
            (SELECT count(*) FROM silver.interconnector_flow_interval)
            , (SELECT count(*) FROM gold.interconnector_market_interval)
            , (SELECT count(*) FROM gold.interconnector_market_state)
            , (
                SELECT
                    count(*)
                FROM
                    gold.interconnector_market_state
                WHERE
                    is_analysis_eligible
                    AND abs(average_planned_utilization - 0.5555555555555556) < 0.000000001
                    AND congestion_state = 'uncongested'
                    AND NOT is_congested
                    AND NOT is_price_separated
            )
        ;
    """
    with duckdb.connect(str(database), read_only=True) as connection:
        counts = connection.execute(query_counts).fetchone()
    assert counts == (288, 48, 48, 48)
