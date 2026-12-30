"""Test feature shapes, time boundaries and persistent homology."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from jepx_market_analytics.analytics.market_frame import DailyMarketData
from jepx_market_analytics.forecasting.config import ForecastFeatures
from jepx_market_analytics.forecasting.features import ForecastDataset, build_forecast_dataset
from jepx_market_analytics.forecasting.preprocessing import (
    restrict_fundamentals_to_training_information,
)
from jepx_market_analytics.forecasting.topology import summarize_persistence


def _market(day_count: int, *, final_shift: float = 0.0) -> DailyMarketData:
    """Create a deterministic market with daily trends and intraday cycles."""
    dates = tuple(date(2024, 1, 1) + timedelta(days=index) for index in range(day_count))
    day = np.arange(day_count, dtype=np.float64)[:, np.newaxis]
    slot = np.arange(48, dtype=np.float64)[np.newaxis, :]
    target = 10.0 + day * 0.1 + np.sin(2.0 * np.pi * slot / 48.0)
    target[-1] += final_shift
    system = target - 0.5
    matched = np.broadcast_to(10000.0 + slot * 10.0 + day, target.shape).copy()
    return DailyMarketData(dates, target, system, matched)


def _settings() -> ForecastFeatures:
    """Configure prior-day and prior-week lags and short rolling windows."""
    return ForecastFeatures(
        target_area="tokyo",
        lag_days=[1, 7],
        rolling_window_days=[7],
        topology_lookback_days=12,
    )


def test_features_exclude_current_day_observations() -> None:
    """Changing target-day prices must leave that day's inputs unchanged."""
    baseline = build_forecast_dataset(_market(25), _settings())
    shifted = build_forecast_dataset(_market(25, final_shift=1000.0), _settings())
    np.testing.assert_allclose(baseline.base_features[-1], shifted.base_features[-1])
    np.testing.assert_allclose(baseline.topology_features[-1], shifted.topology_features[-1])
    assert not np.allclose(baseline.targets[-1], shifted.targets[-1])


def test_dataset_keeps_one_daily_sequence_of_48_intervals() -> None:
    """Align dates and all 48 slots across forecasting models."""
    dataset = build_forecast_dataset(_market(25), _settings())
    assert dataset.base_features.shape[:2] == (13, 48)
    assert dataset.targets.shape == (13, 48)
    assert dataset.base_features.shape[2] == len(dataset.base_feature_names)
    assert dataset.topology_features.shape == (13, len(dataset.topology_feature_names))
    assert dataset.base_feature_names[:9] == (
        "slot_sin",
        "slot_cos",
        "weekday_sin",
        "weekday_cos",
        "year_sin",
        "year_cos",
        "is_weekend",
        "is_holiday",
        "is_weekend_or_holiday",
    )


def test_area_study_can_skip_unused_topology_computation() -> None:
    """
    Represent unused topology in national comparisons with zero columns while retaining baseline
    features.
    """
    dataset = build_forecast_dataset(_market(25), _settings(), include_topology=False)

    assert dataset.topology_features.shape == (13, 0)
    assert dataset.topology_feature_names == ()
    assert dataset.base_features.shape[2] == len(dataset.base_feature_names)


def test_circle_has_longer_one_dimensional_persistence_than_line() -> None:
    """Expect a loop to have a longer maximum H1 lifetime than a line."""
    angle = np.linspace(0.0, 2.0 * np.pi, 20, endpoint=False)
    circle = np.column_stack((np.cos(angle), np.sin(angle)))
    line = np.column_stack((np.linspace(-1.0, 1.0, 20), np.zeros(20)))
    circle_summary = summarize_persistence(circle)
    line_summary = summarize_persistence(line)
    assert circle_summary[4] > line_summary[4]


def test_fundamentals_use_only_configured_historical_lags() -> None:
    """Keep eligible lags invariant to changes on the forecast day and preceding day."""
    from jepx_market_analytics.forecasting.fundamentals import DailyFundamentalsData

    market = _market(40)
    values = np.arange(40 * 48 * 12, dtype=np.float64).reshape(40, 48, 12) + 1.0
    fundamentals = DailyFundamentalsData(market.dates, values)
    settings = ForecastFeatures(
        target_area="tokyo",
        lag_days=[1, 7],
        rolling_window_days=[7],
        topology_lookback_days=12,
        include_fundamentals=True,
        demand_weather_lag_days=[2, 7],
        generation_lag_days=[3, 7],
    )
    baseline = build_forecast_dataset(market, settings, fundamentals)
    shifted_values = values.copy()
    shifted_values[-2:] += 1_000_000.0
    shifted = build_forecast_dataset(
        market,
        settings,
        DailyFundamentalsData(market.dates, shifted_values),
    )
    np.testing.assert_allclose(baseline.fundamental_features[-1], shifted.fundamental_features[-1])
    assert baseline.fundamental_features.shape[2] == len(baseline.fundamental_feature_names)


def test_fundamental_selection_uses_training_period_only() -> None:
    """Exclude training constants even if they vary during evaluation."""
    values = np.ones((4, 48, 2), dtype=np.float64)
    values[:2, :, 0] = np.arange(96, dtype=np.float64).reshape(2, 48)
    values[2:, :, 1] = 100.0
    dataset = ForecastDataset(
        dates=tuple(date(2026, 1, day) for day in range(1, 5)),
        base_features=np.ones((4, 48, 1), dtype=np.float64),
        topology_features=np.empty((4, 0), dtype=np.float64),
        fundamental_features=values,
        targets=np.ones((4, 48), dtype=np.float64),
        base_feature_names=("base",),
        topology_feature_names=(),
        fundamental_feature_names=("observed", "training_constant"),
    )
    training = np.asarray([True, True, False, False], dtype=np.bool_)
    validation = np.asarray([False, False, True, False], dtype=np.bool_)
    evaluation = np.asarray([False, False, False, True], dtype=np.bool_)

    selected, _, _, _, report = restrict_fundamentals_to_training_information(
        dataset, training, validation, evaluation
    )

    assert selected.fundamental_feature_names == ("observed",)
    assert report.dropped_constant_feature_names == ("training_constant",)


def test_future_fundamental_missing_day_is_removed_from_every_model() -> None:
    """Drop future dates with missing selected exogenous inputs from all comparison samples."""
    values = np.arange(4 * 48, dtype=np.float64).reshape(4, 48, 1)
    values[-1, 0, 0] = np.nan
    dataset = ForecastDataset(
        dates=tuple(date(2026, 1, day) for day in range(1, 5)),
        base_features=np.ones((4, 48, 1), dtype=np.float64),
        topology_features=np.empty((4, 0), dtype=np.float64),
        fundamental_features=values,
        targets=np.ones((4, 48), dtype=np.float64),
        base_feature_names=("base",),
        topology_feature_names=(),
        fundamental_feature_names=("observed",),
    )
    training = np.asarray([True, True, False, False], dtype=np.bool_)
    validation = np.asarray([False, False, True, False], dtype=np.bool_)
    evaluation = np.asarray([False, False, False, True], dtype=np.bool_)

    selected, _, _, evaluation_selected, report = restrict_fundamentals_to_training_information(
        dataset, training, validation, evaluation
    )

    assert len(selected.dates) == 3
    assert not np.any(evaluation_selected)
    assert report.excluded_evaluation_days == 1
