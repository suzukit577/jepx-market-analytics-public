"""
Read interconnector congestion from public DuckDB and compare VaR exceedance rates retrospectively.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import duckdb

from jepx_market_analytics.risk.backtest_models import (
    BacktestOutcome,
    ConditionBacktestSummary,
)
from jepx_market_analytics.risk.measures import TailRiskMethod


@dataclass(frozen=True)
class InterconnectorIntervalState:
    """Record whether specified boundaries were congested during one half-hour."""

    market_interval_start: datetime
    is_any_congested: bool


def load_interconnector_states(
    database: Path, interconnector_codes: Sequence[str]
) -> tuple[InterconnectorIntervalState, ...]:
    """Aggregate only the selected Gold boundaries into half-hourly congestion indicators."""
    if not database.is_file():
        raise ValueError(f"Public market database does not exist: {database.name}.")
    if not interconnector_codes:
        raise ValueError("At least one interconnector code is required.")
    query = """
        SELECT
            CAST(market_interval_start AS VARCHAR) AS market_interval_start
            , bool_or(is_congested) AS is_any_congested
        FROM
            gold.interconnector_market_state
        WHERE
            is_analysis_eligible
            AND interconnector_code IN (SELECT unnest(?))
        GROUP BY
            market_interval_start
        ORDER BY
            market_interval_start ASC
        ;
    """
    try:
        with duckdb.connect(str(database), read_only=True) as connection:
            rows = connection.execute(query, [list(interconnector_codes)]).fetchall()
    except duckdb.Error as exc:
        raise ValueError(f"Cannot read interconnector market states: {exc}") from exc
    if not rows:
        raise ValueError("Public market database contains no selected interconnector states.")
    return tuple(
        InterconnectorIntervalState(
            market_interval_start=datetime.fromisoformat(str(row[0])),
            is_any_congested=bool(row[1]),
        )
        for row in rows
    )


def summarize_interconnector_conditions(
    outcomes: tuple[BacktestOutcome, ...],
    states: tuple[InterconnectorIntervalState, ...],
) -> tuple[ConditionBacktestSummary, ...]:
    """
    Compare exceedances by congestion using only slots with the requested boundaries available.
    """
    state_by_time = {state.market_interval_start: state for state in states}
    grouped: dict[tuple[TailRiskMethod, float, str], list[bool]] = defaultdict(list)
    for outcome in outcomes:
        state = state_by_time.get(outcome.delivery_start)
        if state is None:
            continue
        group = "congested" if state.is_any_congested else "uncongested"
        grouped[(outcome.method, outcome.confidence_level, group)].append(outcome.is_exceedance)
    summaries = []
    for key in sorted(grouped, key=lambda item: (item[1], item[0], item[2])):
        method, confidence_level, group = key
        indicators = grouped[key]
        exceedances = sum(indicators)
        summaries.append(
            ConditionBacktestSummary(
                method=method,
                confidence_level=confidence_level,
                dimension="exposure_boundary_congestion",
                group=group,
                observations=len(indicators),
                exceedances=exceedances,
                observed_rate=exceedances / len(indicators),
            )
        )
    if not summaries:
        raise ValueError("Risk evaluation period does not overlap selected interconnector states.")
    return tuple(summaries)
