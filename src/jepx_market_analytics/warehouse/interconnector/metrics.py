"""Summarize OCCTO flow coverage and missingness from monthly records."""

from __future__ import annotations

from dataclasses import dataclass

from jepx_market_analytics.data.interconnector_source import InterconnectorSourceRecord


@dataclass(frozen=True)
class InterconnectorSourceSummary:
    """Store monthly CSV row counts, usable rows and missing grid points."""

    first_period: str
    last_period: str
    snapshots: int
    source_rows: int
    usable_rows: int
    empty_rows: int
    incomplete_groups: int
    missing_grid_rows: int


def summarize_interconnector_sources(
    records: list[InterconnectorSourceRecord],
) -> InterconnectorSourceSummary:
    """Aggregate ordered input records into quality metrics for public results."""
    if not records:
        raise ValueError("Interconnector source records must not be empty.")
    periods = [record.period for record in records]
    return InterconnectorSourceSummary(
        first_period=min(periods),
        last_period=max(periods),
        snapshots=len(records),
        source_rows=sum(record.rows for record in records),
        usable_rows=sum(record.usable_rows for record in records),
        empty_rows=sum(record.empty_rows for record in records),
        incomplete_groups=sum(record.incomplete_groups for record in records),
        missing_grid_rows=sum(record.missing_grid_rows for record in records),
    )
