"""Build calendar, lagged and topological features for the next 48 prices."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.analytics.market_frame import DailyMarketData
from jepx_market_analytics.core.calendar import CALENDAR_FEATURE_NAMES, calendar_feature_values
from jepx_market_analytics.forecasting.config import ForecastFeatures
from jepx_market_analytics.forecasting.fundamentals import DailyFundamentalsData
from jepx_market_analytics.forecasting.topology import (
    TOPOLOGY_FEATURE_NAMES,
    build_daily_market_states,
    build_rolling_topology_features,
)


@dataclass(frozen=True)
class ForecastDataset:
    """Share dates, features and targets for 48 daily slots across models."""

    dates: tuple[date, ...]
    base_features: NDArray[np.float64]
    topology_features: NDArray[np.float64]
    fundamental_features: NDArray[np.float64]
    targets: NDArray[np.float64]
    base_feature_names: tuple[str, ...]
    topology_feature_names: tuple[str, ...]
    fundamental_feature_names: tuple[str, ...]


def _calendar_features(current_date: date) -> tuple[NDArray[np.float64], tuple[str, ...]]:
    """Build cyclic features from calendar and slot information known before delivery."""
    slots = np.arange(48, dtype=np.float64)
    daily_values = calendar_feature_values(current_date)
    # Encode periodic boundaries continuously across year-end and the 23:30 slot.
    values = np.column_stack(
        (
            np.sin(2.0 * np.pi * slots / 48.0),
            np.cos(2.0 * np.pi * slots / 48.0),
            *(np.full(48, value) for value in daily_values),
        )
    )
    names = ("slot_sin", "slot_cos", *CALENDAR_FEATURE_NAMES)
    return values, names


def _lag_features(
    market: DailyMarketData,
    index: int,
    lag_days: list[int],
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """Extract same-slot prices, volumes and spreads only for published past days."""
    values: list[NDArray[np.float64]] = []
    names: list[str] = []
    basis = market.area_basis
    series = (
        ("target_price", market.target_price),
        ("system_price", market.system_price),
        ("matched_mwh", market.matched_mwh),
        ("area_basis", basis),
    )
    for lag in lag_days:
        for name, observations in series:
            values.append(observations[index - lag][:, np.newaxis])
            names.append(f"{name}_lag_{lag}d")
    return values, names


def _rolling_features(
    market: DailyMarketData,
    index: int,
    windows: list[int],
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """
    Summarize recent levels and variation over past windows for each slot while retaining all
    samples.
    """
    values: list[NDArray[np.float64]] = []
    names: list[str] = []
    series = (
        ("target_price", market.target_price),
        ("system_price", market.system_price),
        ("matched_mwh", market.matched_mwh),
        ("area_basis", market.area_basis),
    )
    for window in windows:
        for name, observations in series:
            history = observations[index - window : index]
            values.extend(
                (
                    np.mean(history, axis=0)[:, np.newaxis],
                    np.std(history, axis=0)[:, np.newaxis],
                )
            )
            names.extend((f"{name}_mean_{window}d", f"{name}_std_{window}d"))
    return values, names


def _previous_day_summary(
    market: DailyMarketData,
    index: int,
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """Include the previous day's level and range across all 48 slots for tabular models."""
    previous_price = market.target_price[index - 1]
    previous_basis = market.area_basis[index - 1]
    summaries = (
        ("previous_day_price_mean", float(np.mean(previous_price))),
        ("previous_day_price_std", float(np.std(previous_price))),
        ("previous_day_price_max", float(np.max(previous_price))),
        ("previous_day_price_min", float(np.min(previous_price))),
        ("previous_day_abs_basis_max", float(np.max(np.abs(previous_basis)))),
    )
    return [np.full((48, 1), value) for _, value in summaries], [name for name, _ in summaries]


def _fundamental_features(
    fundamentals: DailyFundamentalsData,
    index: int,
    settings: ForecastFeatures,
) -> tuple[list[NDArray[np.float64]], list[str]]:
    """Extract lagged demand, weather and generation for matching slots by publication delay."""
    values: list[NDArray[np.float64]] = []
    names: list[str] = []
    demand_weather_indices = range(4)
    generation_indices = range(4, len(fundamentals.series_names))
    # Apply distinct publication lags to demand and weather versus generation.
    for lag in settings.demand_weather_lag_days:
        for feature in demand_weather_indices:
            values.append(fundamentals.values[index - lag, :, feature][:, np.newaxis])
            names.append(f"{fundamentals.series_names[feature]}_lag_{lag}d")
    for lag in settings.generation_lag_days:
        for feature in generation_indices:
            values.append(fundamentals.values[index - lag, :, feature][:, np.newaxis])
            names.append(f"{fundamentals.series_names[feature]}_lag_{lag}d")
    return values, names


def build_forecast_dataset(
    market: DailyMarketData,
    settings: ForecastFeatures,
    fundamentals: DailyFundamentalsData | None = None,
    *,
    include_topology: bool = True,
) -> ForecastDataset:
    """Build shared features using only information available before each forecast date.

    Start all variants after the longest lookback so extra features leave the evaluation
    sample unchanged.
    """
    if settings.include_fundamentals:
        if fundamentals is None or fundamentals.dates != market.dates:
            raise ValueError("Forecast fundamentals must align with all market dates.")
    fundamental_lags = (
        [*settings.demand_weather_lag_days, *settings.generation_lag_days]
        if settings.include_fundamentals
        else [1]
    )
    # Different start dates would confound feature effects with sample periods.
    history_days = max(
        max(settings.lag_days),
        max(settings.rolling_window_days),
        settings.topology_lookback_days,
        max(fundamental_lags),
    )
    if len(market.dates) <= history_days:
        raise ValueError("Market history is too short for the configured forecast features.")

    if include_topology:
        states = build_daily_market_states(
            market.target_price,
            market.system_price,
            market.matched_mwh,
        )
        topology = build_rolling_topology_features(states, settings.topology_lookback_days)
    else:
        # Skip unused topological feature calculations in national comparisons.
        topology = np.empty((len(market.dates), 0), dtype=np.float64)
    daily_features: list[NDArray[np.float64]] = []
    daily_fundamentals: list[NDArray[np.float64]] = []
    feature_names: tuple[str, ...] | None = None
    fundamental_names: tuple[str, ...] = ()
    for index in range(history_days, len(market.dates)):
        calendar, calendar_names = _calendar_features(market.dates[index])
        lag_values, lag_names = _lag_features(market, index, settings.lag_days)
        rolling_values, rolling_names = _rolling_features(
            market,
            index,
            settings.rolling_window_days,
        )
        summary_values, summary_names = _previous_day_summary(market, index)
        values = np.column_stack((calendar, *lag_values, *rolling_values, *summary_values))
        names = (*calendar_names, *lag_names, *rolling_names, *summary_names)
        if feature_names is None:
            feature_names = names
        elif feature_names != names:
            # Stop if column order changes across dates because it determines coefficient meanings.
            raise AssertionError("Forecast feature order changed between dates.")
        daily_features.append(values)
        if fundamentals is not None and settings.include_fundamentals:
            fundamental_values, current_names = _fundamental_features(fundamentals, index, settings)
            current_fundamental_names = tuple(current_names)
            if fundamental_names and fundamental_names != current_fundamental_names:
                raise AssertionError("Fundamentals feature order changed between dates.")
            fundamental_names = current_fundamental_names
            daily_fundamentals.append(np.column_stack(fundamental_values))

    base = np.stack(daily_features)
    selected_topology = topology[history_days:]
    targets = market.target_price[history_days:]
    fundamental_array = (
        np.stack(daily_fundamentals)
        if daily_fundamentals
        else np.empty((len(targets), 48, 0), dtype=np.float64)
    )
    # Keep missing exogenous values until the training split determines eligibility.
    if not np.isfinite(base).all() or not np.isfinite(selected_topology).all():
        raise ValueError("Forecast features contain a non-finite value.")
    if feature_names is None:
        raise AssertionError("Forecast features were not constructed.")
    return ForecastDataset(
        dates=market.dates[history_days:],
        base_features=base,
        topology_features=selected_topology,
        fundamental_features=fundamental_array,
        targets=targets,
        base_feature_names=feature_names,
        topology_feature_names=TOPOLOGY_FEATURE_NAMES if include_topology else (),
        fundamental_feature_names=fundamental_names,
    )
