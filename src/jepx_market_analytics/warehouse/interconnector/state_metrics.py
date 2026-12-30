"""Summarize interconnector market states overall and by boundary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import SupportsFloat

import duckdb


@dataclass(frozen=True)
class InterconnectorMarketStateSummary:
    """Aggregate half-hour states with known directions and prices across the full period."""

    delivery_start_date: date
    delivery_end_date: date
    market_state_rows: int
    analysis_eligible_rows: int
    ambiguous_boundary_price_rows: int
    congestion_classified_rows: int
    capacity_unavailable_rows: int
    capacity_unavailable_and_price_separated_rows: int
    congested_rows: int
    price_separated_rows: int
    congested_and_price_separated_rows: int
    congested_price_separation_rate: float | None
    uncongested_price_separation_rate: float | None
    mean_abs_spread_when_congested_yen_per_kwh: float | None
    mean_abs_spread_when_uncongested_yen_per_kwh: float | None
    mean_sensitivity_when_congested_yen_per_kwh: float | None
    mean_sensitivity_when_uncongested_yen_per_kwh: float | None


@dataclass(frozen=True)
class InterconnectorBoundarySummary:
    """Summarize congestion, spreads and sensitivity for one boundary."""

    interconnector_code: str
    boundary_label: str
    boundary_kind: str
    delivery_start_date: date
    delivery_end_date: date
    analysis_eligible_rows: int
    congestion_classified_rows: int
    capacity_unavailable_rows: int
    congestion_rate: float
    price_separation_rate: float
    mean_planned_utilization: float
    maximum_planned_utilization: float
    mean_abs_directional_spread_yen_per_kwh: float
    mean_abs_spread_when_congested_yen_per_kwh: float | None
    mean_abs_spread_when_uncongested_yen_per_kwh: float | None
    mean_max_abs_1000_mw_response_yen_per_kwh: float


def _optional_float(value: SupportsFloat | None) -> float | None:
    """Return missing values for conditional means with no matching slots."""
    return None if value is None else float(value)


def summarize_interconnector_market_state(
    path: Path,
) -> tuple[InterconnectorMarketStateSummary, tuple[InterconnectorBoundarySummary, ...]]:
    """Compute overall and per-boundary metrics using eligible rows only."""
    query_summary = """
        SELECT
            min(delivery_date) FILTER (WHERE is_analysis_eligible)
            , max(delivery_date) FILTER (WHERE is_analysis_eligible)
            , count(*)
            , count(*) FILTER (WHERE is_analysis_eligible)
            , count(*) FILTER (
                WHERE actual_flow_count > 0 AND NOT boundary_price_homogeneous
            )
            , count(*) FILTER (
                WHERE is_analysis_eligible
                    AND congestion_state IN ('congested', 'uncongested')
            )
            , count(*) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'capacity_unavailable'
            )
            , count(*) FILTER (
                WHERE is_analysis_eligible
                    AND congestion_state = 'capacity_unavailable'
                    AND is_price_separated
            )
            , count(*) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'congested'
            )
            , count(*) FILTER (WHERE is_analysis_eligible AND is_price_separated)
            , count(*) FILTER (
                WHERE is_analysis_eligible
                    AND congestion_state = 'congested'
                    AND is_price_separated
            )
            , avg(CAST(is_price_separated AS DOUBLE)) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'congested'
            )
            , avg(CAST(is_price_separated AS DOUBLE)) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'uncongested'
            )
            , avg(abs(direction_aligned_price_spread_yen_per_kwh)) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'congested'
            )
            , avg(abs(direction_aligned_price_spread_yen_per_kwh)) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'uncongested'
            )
            , avg(max_abs_1000_mw_response_yen_per_kwh) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'congested'
            )
            , avg(max_abs_1000_mw_response_yen_per_kwh) FILTER (
                WHERE is_analysis_eligible AND congestion_state = 'uncongested'
            )
        FROM
            gold.interconnector_market_state
        ;
    """
    query_boundaries = """
        SELECT
            interconnector_code
            , boundary_label
            , boundary_kind
            , min(delivery_date)
            , max(delivery_date)
            , count(*)
            , count(*) FILTER (
                WHERE congestion_state IN ('congested', 'uncongested')
            )
            , count(*) FILTER (WHERE congestion_state = 'capacity_unavailable')
            , avg(CAST(is_congested AS DOUBLE)) FILTER (
                WHERE congestion_state IN ('congested', 'uncongested')
            )
            , avg(CAST(is_price_separated AS DOUBLE))
            , avg(average_planned_utilization)
            , max(maximum_planned_utilization)
            , avg(abs(direction_aligned_price_spread_yen_per_kwh))
            , avg(abs(direction_aligned_price_spread_yen_per_kwh)) FILTER (
                WHERE congestion_state = 'congested'
            )
            , avg(abs(direction_aligned_price_spread_yen_per_kwh)) FILTER (
                WHERE congestion_state = 'uncongested'
            )
            , avg(max_abs_1000_mw_response_yen_per_kwh)
        FROM
            gold.interconnector_market_state
        WHERE
            is_analysis_eligible
        GROUP BY
            interconnector_code
            , boundary_label
            , boundary_kind
        ORDER BY
            interconnector_code ASC
        ;
    """
    with duckdb.connect(str(path), read_only=True) as connection:
        total = connection.execute(query_summary).fetchone()
        boundary_rows = connection.execute(query_boundaries).fetchall()
    if total is None or total[0] is None or total[1] is None:
        raise ValueError("Interconnector market state contains no eligible rows.")
    summary = InterconnectorMarketStateSummary(
        date.fromisoformat(str(total[0])),
        date.fromisoformat(str(total[1])),
        *(int(value) for value in total[2:11]),
        *(_optional_float(value) for value in total[11:]),
    )
    boundaries = tuple(
        InterconnectorBoundarySummary(
            str(row[0]),
            str(row[1]),
            str(row[2]),
            date.fromisoformat(str(row[3])),
            date.fromisoformat(str(row[4])),
            int(row[5]),
            int(row[6]),
            int(row[7]),
            float(row[8]),
            float(row[9]),
            float(row[10]),
            float(row[11]),
            float(row[12]),
            _optional_float(row[13]),
            _optional_float(row[14]),
            float(row[15]),
        )
        for row in boundary_rows
    )
    return summary, boundaries
