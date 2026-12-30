"""Test retrospective alignment of VaR exceedances with public DuckDB interconnector states."""

from datetime import datetime, timedelta
from pathlib import Path

import duckdb

from jepx_market_analytics.data.contracts import JST
from jepx_market_analytics.risk.backtest_models import BacktestOutcome
from jepx_market_analytics.risk.state_diagnostics import (
    load_interconnector_states,
    summarize_interconnector_conditions,
)


def test_summarizes_exceedances_by_interconnector_congestion(tmp_path: Path) -> None:
    """Group available boundaries by half-hour and report exceedance rates by congestion."""
    database = tmp_path / "market.duckdb"
    start = datetime(2025, 4, 1, tzinfo=JST)
    query_create_schema = "CREATE SCHEMA gold;"
    query_create_table = """
        CREATE TABLE gold.interconnector_market_state (
            market_interval_start TIMESTAMPTZ
            , interconnector_code VARCHAR
            , is_congested BOOLEAN
            , is_analysis_eligible BOOLEAN
        )
        ;
    """
    query_insert = """
        INSERT INTO gold.interconnector_market_state (
            market_interval_start
            , interconnector_code
            , is_congested
            , is_analysis_eligible
        )
        VALUES
            (?, ?, ?, ?)
        ;
    """
    with duckdb.connect(str(database)) as connection:
        connection.execute(query_create_schema)
        connection.execute(query_create_table)
        connection.executemany(
            query_insert,
            [
                (start, "02", True, True),
                (start, "03", False, True),
                (start + timedelta(minutes=30), "02", False, True),
            ],
        )
    outcomes = (
        BacktestOutcome(start, "historical", 0.99, 2.0, 1.0, 3.0, True),
        BacktestOutcome(start + timedelta(minutes=30), "historical", 0.99, 0.0, 1.0, 3.0, False),
    )
    states = load_interconnector_states(database, ("02", "03"))
    summaries = summarize_interconnector_conditions(outcomes, states)
    assert [(row.group, row.observed_rate) for row in summaries] == [
        ("congested", 1.0),
        ("uncongested", 0.0),
    ]
