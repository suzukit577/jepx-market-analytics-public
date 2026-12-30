"""Read observed features for 48 daily slots from the extended DuckDB by availability time."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
from numpy.typing import NDArray

FUNDAMENTAL_SERIES_NAMES = (
    "demand_mwh_per_hour",
    "temperature_c",
    "wind_speed_mps",
    "solar_radiation_mj_m2",
    "nuclear_generation_mwh",
    "hydro_generation_mwh",
    "coal_generation_mwh",
    "gas_generation_mwh",
    "oil_generation_mwh",
    "wind_generation_mwh",
    "solar_generation_mwh",
    "other_generation_mwh",
)


@dataclass(frozen=True)
class DailyFundamentalsData:
    """Align demand, weather and publicly reported generation with market dates."""

    dates: tuple[date, ...]
    values: NDArray[np.float64]
    series_names: tuple[str, ...] = FUNDAMENTAL_SERIES_NAMES


def _fill_historical_weather(values: NDArray[np.float64]) -> NDArray[np.float64]:
    """Interpolate only isolated weather gaps within a fully historical day."""
    result = values.copy()
    weather_indices = (1, 2, 3)
    slots = np.arange(48, dtype=np.float64)
    for day in range(result.shape[0]):
        for feature in weather_indices:
            series = result[day, :, feature]
            observed = np.isfinite(series)
            if observed.all():
                continue
            if observed.sum() < 2:
                raise ValueError("A historical weather day has fewer than two observations.")
            result[day, :, feature] = np.interp(slots, slots[observed], series[observed])
    return result


def load_daily_fundamentals(
    database: Path,
    area_id: str,
    delivery_start: date,
    delivery_end: date,
) -> DailyFundamentalsData:
    """Read fundamentals in fixed model order from the half-hourly Gold join."""
    query = """
        SELECT
            delivery_date
            , slot
            , demand_mwh_per_hour
            , temperature_c
            , wind_speed_mps
            , solar_radiation_mj_m2
            , nuclear_mwh
            , hydro_mwh
            , coal_mwh
            , gas_mwh
            , oil_mwh
            , wind_mwh
            , solar_mwh
            , other_mwh
        FROM
            gold.area_fundamentals_interval
        WHERE
            area_id = ?
            AND delivery_date BETWEEN ? AND ?
        ORDER BY
            delivery_date ASC
            , slot ASC
        ;
    """
    try:
        with duckdb.connect(str(database), read_only=True) as connection:
            rows = connection.execute(query, (area_id, delivery_start, delivery_end)).fetchall()
    except duckdb.Error as exc:
        raise ValueError(f"Cannot load forecast fundamentals: {exc}") from exc
    if not rows:
        raise ValueError("Forecast fundamentals are empty.")
    dates = tuple(sorted({row[0] for row in rows}))
    if len(rows) != len(dates) * 48:
        raise ValueError("Forecast fundamentals must contain exactly 48 intervals per day.")
    for index, current_date in enumerate(dates):
        daily_rows = rows[index * 48 : (index + 1) * 48]
        if [int(row[1]) for row in daily_rows] != list(range(1, 49)):
            raise ValueError(f"Forecast fundamentals have invalid slots on {current_date}.")
    values = np.asarray(
        [[float(value) if value is not None else np.nan for value in row[2:]] for row in rows],
        dtype=np.float64,
    ).reshape(len(dates), 48, len(FUNDAMENTAL_SERIES_NAMES))
    values = _fill_historical_weather(values)
    # Using missingness over the full period would leak evaluation conditions into column selection.
    # Keep all candidates here and select on training data only after splitting.
    return DailyFundamentalsData(dates, values)
