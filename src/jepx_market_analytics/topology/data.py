"""Read complete daily area prices for TDA from public DuckDB."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.core.areas import AREA_IDS


@dataclass(frozen=True)
class TopologyMarketData:
    """Keep complete days with 48 slots across nine areas and track excluded days."""

    dates: tuple[date, ...]
    area_prices: NDArray[np.float64]
    system_price: NDArray[np.float64]
    skipped_dates: tuple[date, ...]

    def prices_for(self, area_id: str) -> NDArray[np.float64]:
        """Return one area’s prices by date across 48 slots."""
        if area_id == "system":
            return self.system_price
        try:
            area_index = AREA_IDS.index(area_id)
        except ValueError as exc:
            raise ValueError(f"Unknown area_id: {area_id}.") from exc
        return self.area_prices[:, :, area_index]


def load_topology_market_data(
    database: Path,
    delivery_start: date,
    delivery_end: date,
) -> TopologyMarketData:
    """
    Exclude incomplete days without interpolation and align remaining arrays in a fixed area order.
    """
    query = """
        SELECT
            area.delivery_date
            , area.slot
            , area.area_id
            , area.area_price_yen_per_kwh
            , market.system_price_yen_per_kwh
        FROM
            gold.area_price AS area
        INNER JOIN silver.market_interval AS market
            ON area.delivery_start = market.delivery_start
        WHERE
            area.delivery_date BETWEEN ? AND ?
        ORDER BY
            area.delivery_date ASC
            , area.slot ASC
            , area.area_id ASC
        ;
    """
    try:
        # Open the warehouse read-only to prevent writes during analysis.
        with duckdb.connect(str(database), read_only=True) as connection:
            rows = connection.execute(query, (delivery_start, delivery_end)).fetchall()
    except duckdb.Error as exc:
        raise ValueError(f"Cannot load topology market data: {exc}") from exc
    if not rows:
        raise ValueError("Topology market data is empty.")

    by_date: dict[date, dict[tuple[int, str], float]] = {}
    system_by_date: dict[date, dict[int, float]] = {}
    invalid_dates: set[date] = set()
    for delivery_date, slot, area_id, price, system_price in rows:
        daily = by_date.setdefault(delivery_date, {})
        system_daily = system_by_date.setdefault(delivery_date, {})
        if area_id not in AREA_IDS:
            continue
        if price is None or system_price is None:
            invalid_dates.add(delivery_date)
            continue
        key = (int(slot), str(area_id))
        if key in daily:
            raise ValueError(f"Topology market data contains duplicate rows on {delivery_date}.")
        daily[key] = float(price)
        system_value = float(system_price)
        if int(slot) in system_daily and system_daily[int(slot)] != system_value:
            raise ValueError(f"Topology system price conflicts on {delivery_date}.")
        system_daily[int(slot)] = system_value

    expected = {(slot, area) for slot in range(1, 49) for area in AREA_IDS}
    dates: list[date] = []
    skipped: list[date] = []
    daily_arrays: list[NDArray[np.float64]] = []
    system_arrays: list[NDArray[np.float64]] = []
    for current_date in sorted(by_date):
        daily = by_date[current_date]
        system_daily = system_by_date.get(current_date, {})
        if (
            current_date in invalid_dates
            or set(daily) != expected
            or set(system_daily) != set(range(1, 49))
        ):
            # Drop entire incomplete days to keep imputation assumptions out of PH.
            skipped.append(current_date)
            continue
        values = np.asarray(
            [[daily[(slot, area)] for area in AREA_IDS] for slot in range(1, 49)],
            dtype=np.float64,
        )
        system_values = np.asarray([system_daily[slot] for slot in range(1, 49)], dtype=np.float64)
        if not np.isfinite(values).all() or not np.isfinite(system_values).all():
            skipped.append(current_date)
            continue
        dates.append(current_date)
        daily_arrays.append(values)
        system_arrays.append(system_values)
    if not daily_arrays:
        raise ValueError("Topology market data has no complete day.")
    return TopologyMarketData(
        dates=tuple(dates),
        area_prices=np.stack(daily_arrays),
        system_price=np.stack(system_arrays),
        skipped_dates=tuple(skipped),
    )
