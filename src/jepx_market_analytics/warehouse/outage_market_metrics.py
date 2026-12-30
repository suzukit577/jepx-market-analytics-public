"""Compare daily JEPX outcomes on days with and without outage starts."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import numpy as np

from jepx_market_analytics.core.areas import AREA_IDS
from jepx_market_analytics.data.market import MarketInterval, MarketTable
from jepx_market_analytics.data.outage import OutageSnapshot
from jepx_market_analytics.warehouse.outage_metrics import latest_outages

EVENT_LABELS = {
    "planned": "計画停止",
    "unplanned": "計画外停止",
    "reduction": "出力低下",
}


@dataclass(frozen=True)
class OutageStartDayComparison:
    """Represent daily market averages by presence of an outage start type."""

    event_type: str
    days_with_event_starts: int
    days_without_event_starts: int
    mean_event_starts_on_event_days: float
    mean_system_price_with_yen_per_kwh: float
    mean_system_price_without_yen_per_kwh: float
    system_price_difference_yen_per_kwh: float
    mean_max_absolute_basis_with_yen_per_kwh: float
    mean_max_absolute_basis_without_yen_per_kwh: float
    max_absolute_basis_difference_yen_per_kwh: float


def _daily_market(table: MarketTable) -> dict[date, tuple[float, float]]:
    """Average prices and separation over equally weighted daily slots."""
    groups: dict[date, list[MarketInterval]] = defaultdict(list)
    for row in table.intervals:
        groups[row.delivery_start.date()].append(row)
    daily = {}
    for day, rows in groups.items():
        system = np.asarray([row.system_price_yen_per_kwh for row in rows])
        max_basis = np.asarray(
            [
                max(abs(row.area_price(area) - row.system_price_yen_per_kwh) for area in AREA_IDS)
                for row in rows
            ]
        )
        daily[day] = (float(np.mean(system)), float(np.mean(max_basis)))
    return daily


def compare_outage_start_days(
    table: MarketTable, snapshot: OutageSnapshot
) -> tuple[OutageStartDayComparison, ...]:
    """Compare outcomes by outage starts without inferring causation."""
    daily = _daily_market(table)
    latest = latest_outages(snapshot.events)
    results = []
    for label, source_type in EVENT_LABELS.items():
        starts: dict[date, int] = defaultdict(int)
        for event in latest:
            if event.outage_type == source_type and event.outage_start.date() in daily:
                starts[event.outage_start.date()] += 1
        with_days = [day for day in daily if day in starts]
        without_days = [day for day in daily if day not in starts]
        if not with_days or not without_days:
            raise ValueError(f"Event comparison for {label} requires both day groups.")
        with_price = float(np.mean([daily[day][0] for day in with_days]))
        without_price = float(np.mean([daily[day][0] for day in without_days]))
        with_basis = float(np.mean([daily[day][1] for day in with_days]))
        without_basis = float(np.mean([daily[day][1] for day in without_days]))
        # Weight days equally to limit the influence of months with many outages.
        results.append(
            OutageStartDayComparison(
                label,
                len(with_days),
                len(without_days),
                float(np.mean([starts[day] for day in with_days])),
                with_price,
                without_price,
                with_price - without_price,
                with_basis,
                without_basis,
                with_basis - without_basis,
            )
        )
    return tuple(results)
