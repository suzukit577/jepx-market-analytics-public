"""Select the latest outage revisions and summarize their composition."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

import numpy as np

from jepx_market_analytics.data.outage import OutageEvent, OutageSnapshot

AREA_ORDER = (
    "hokkaido",
    "tohoku",
    "tokyo",
    "chubu",
    "hokuriku",
    "kansai",
    "chugoku",
    "shikoku",
    "kyushu",
    "okinawa",
)


@dataclass(frozen=True)
class OutageSummary:
    """Store snapshot counts, revisions, outage types and coverage."""

    downloaded_at: datetime
    records: int
    logical_events: int
    revision_rows: int
    planned_events: int
    unplanned_events: int
    reduction_events: int
    earliest_outage_start: datetime
    latest_outage_start: datetime
    earliest_last_update: datetime
    latest_last_update: datetime
    events_starting_in_market_period: int


@dataclass(frozen=True)
class OutageAreaSummary:
    """Store current outage counts and reported impact by delivery area."""

    area: str
    events: int
    planned_events: int
    unplanned_events: int
    reduction_events: int
    mean_event_impact_mw: float
    p95_event_impact_mw: float
    events_starting_in_market_period: int


def latest_outages(events: tuple[OutageEvent, ...]) -> tuple[OutageEvent, ...]:
    """Select the latest row for each documented approximate outage ID."""
    selected: dict[tuple[str, str, str, datetime], OutageEvent] = {}
    for event in events:
        key = (event.area_id, event.plant_code, event.unit_name, event.outage_start)
        existing = selected.get(key)
        # HJKS provides no outage ID. Order revisions by update time and original row order.
        if existing is None or (event.last_updated_at, event.source_row_number) > (
            existing.last_updated_at,
            existing.source_row_number,
        ):
            selected[key] = event
    return tuple(
        sorted(
            selected.values(),
            key=lambda event: (event.outage_start, event.area_id, event.source_row_number),
        )
    )


def _in_period(event: OutageEvent, start: date, end: date) -> bool:
    """Check whether an outage starts within the market analysis period."""
    return start <= event.outage_start.date() <= end


def summarize_outages(
    snapshot: OutageSnapshot, market_start: date, market_end: date
) -> OutageSummary:
    """Summarize current outages while retaining source revision counts."""
    latest = latest_outages(snapshot.events)
    types = [event.outage_type for event in latest]
    return OutageSummary(
        snapshot.downloaded_at,
        len(snapshot.events),
        len(latest),
        len(snapshot.events) - len(latest),
        types.count("計画停止"),
        types.count("計画外停止"),
        types.count("出力低下"),
        min(event.outage_start for event in latest),
        max(event.outage_start for event in latest),
        min(event.last_updated_at for event in snapshot.events),
        max(event.last_updated_at for event in snapshot.events),
        sum(_in_period(event, market_start, market_end) for event in latest),
    )


def summarize_outage_areas(
    snapshot: OutageSnapshot, market_start: date, market_end: date
) -> tuple[OutageAreaSummary, ...]:
    """Summarize the latest outages by HJKS delivery area."""
    latest = latest_outages(snapshot.events)
    summaries = []
    for area in AREA_ORDER:
        events = tuple(event for event in latest if event.area_id == area)
        # Preserve missing areas without substituting misleading zero MW statistics.
        if not events:
            continue
        impacts = np.asarray([event.impact_mw for event in events], dtype=float)
        types = [event.outage_type for event in events]
        summaries.append(
            OutageAreaSummary(
                area,
                len(events),
                types.count("計画停止"),
                types.count("計画外停止"),
                types.count("出力低下"),
                float(np.mean(impacts)),
                float(np.quantile(impacts, 0.95)),
                sum(_in_period(event, market_start, market_end) for event in events),
            )
        )
    return tuple(summaries)
