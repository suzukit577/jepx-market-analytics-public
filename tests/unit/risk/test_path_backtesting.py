"""Verify date boundaries and mathematical assumptions in rolling scenario validation."""

from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from jepx_market_analytics.risk.exposure import (
    cumulative_purchase_cost_yen,
    cumulative_purchase_losses_yen,
)
from jepx_market_analytics.risk.path_backtest_artifacts import flatten_path_backtest
from jepx_market_analytics.risk.path_backtest_evaluation import (
    summarize_path_backtest,
    summarize_path_periods,
)
from jepx_market_analytics.risk.path_backtest_models import (
    PathBacktestSettings,
    RollingPathBacktest,
)
from jepx_market_analytics.risk.path_backtesting import backtest_price_paths
from jepx_market_analytics.risk.path_processes import PATH_PROCESS_NAMES


def _history(day_count: int = 38) -> tuple[tuple[date, ...], np.ndarray]:
    """
    Generate complete days with intraday seasonality, gradual state changes and occasional spikes.
    """
    dates = tuple(date(2025, 1, 1) + timedelta(days=offset) for offset in range(day_count))
    slots = np.arange(48, dtype=np.float64)
    curves = []
    for day in range(day_count):
        curve = (
            14.0
            + 2.2 * np.sin(2.0 * np.pi * slots / 48.0)
            + 0.5 * np.sin(day / 4.0 + slots / 9.0)
            + day * 0.01
        )
        if day % 7 == 0:
            curve = curve.copy()
            curve[34:37] += 3.0
        curves.append(curve)
    return dates, np.asarray(curves, dtype=np.float64)


def _settings() -> PathBacktestSettings:
    """Return minimal common settings for short unit tests."""
    return PathBacktestSettings(
        calibration_window_days=30,
        confidence_levels=(0.95, 0.99),
        simulations=1_000,
        random_seed=577,
        ewma_half_life_days=30.0,
        ewma_initialization_days=10,
        factor_count=5,
        price_floor_yen_per_kwh=0.01,
        price_cap_yen_per_kwh=1_000.0,
        mwh_per_interval=1.0,
    )


def test_returns_model_and_origin_results_with_tail_risk_and_path_coverage() -> None:
    """Return losses, exceedances and 48-slot coverage for five methods at each origin."""
    dates, prices = _history()
    result = backtest_price_paths(
        dates,
        prices,
        _settings(),
        evaluation_start=dates[30],
        evaluation_end=dates[31],
    )

    assert len(result.origins) == 2 * len(PATH_PROCESS_NAMES)
    assert [(row.delivery_date, row.model) for row in result.origins] == [
        (delivery_date, model) for delivery_date in dates[30:32] for model in PATH_PROCESS_NAMES
    ]
    for origin in result.origins:
        assert origin.calibration_start == origin.delivery_date - timedelta(days=30)
        assert origin.calibration_end == origin.delivery_date - timedelta(days=1)
        assert origin.calibration_days == 30
        assert len(origin.estimates) == 2
        for estimate in origin.estimates:
            assert estimate.expected_shortfall_yen >= estimate.var_yen
            assert estimate.is_var_exceedance == (origin.realized_loss_yen > estimate.var_yen)
            assert len(estimate.pointwise_interval_lower_yen_per_kwh) == 48
            assert len(estimate.pointwise_interval_upper_yen_per_kwh) == 48
            assert 0.0 <= estimate.pointwise_interval_coverage_rate <= 1.0
            assert min(estimate.pointwise_interval_lower_yen_per_kwh) >= 0.01
            assert max(estimate.pointwise_interval_upper_yen_per_kwh) <= 1_000.0


def test_calibration_excludes_evaluation_day_and_future_prices() -> None:
    """
    Changes on or after the evaluation day leave its calibration and predictive distribution intact.
    """
    dates, prices = _history()
    evaluation_date = dates[32]
    baseline = backtest_price_paths(
        dates,
        prices,
        _settings(),
        evaluation_start=evaluation_date,
        evaluation_end=evaluation_date,
    )

    changed = prices.copy()
    changed[32] += 40.0
    changed[33:] += 80.0
    shifted = backtest_price_paths(
        dates,
        changed,
        _settings(),
        evaluation_start=evaluation_date,
        evaluation_end=evaluation_date,
    )

    for original, modified in zip(baseline.origins, shifted.origins, strict=True):
        assert original.calibration == modified.calibration
        assert original.random_seed == modified.random_seed
        assert original.reference_cost_yen == modified.reference_cost_yen
        assert original.realized_loss_yen != modified.realized_loss_yen
        assert original.spike_threshold_yen_per_kwh == modified.spike_threshold_yen_per_kwh
        assert original.forecast_spike_probability == modified.forecast_spike_probability
        assert original.mean_offdiagonal_correlation == modified.mean_offdiagonal_correlation
        expected_threshold = np.quantile(np.max(prices[2:32], axis=1), 0.95)
        assert original.spike_threshold_yen_per_kwh == pytest.approx(expected_threshold)
        for original_estimate, modified_estimate in zip(
            original.estimates, modified.estimates, strict=True
        ):
            assert original_estimate.var_yen == modified_estimate.var_yen
            assert (
                original_estimate.expected_shortfall_yen == modified_estimate.expected_shortfall_yen
            )


def test_repeated_and_subset_runs_use_identical_origin_seeds() -> None:
    """Reproduce random streams for a date and model across evaluation subsets."""
    dates, prices = _history()
    full = backtest_price_paths(
        dates,
        prices,
        _settings(),
        evaluation_start=dates[30],
        evaluation_end=dates[31],
    )
    subset = backtest_price_paths(
        dates,
        prices,
        _settings(),
        evaluation_start=dates[31],
        evaluation_end=dates[31],
    )
    repeated = backtest_price_paths(
        dates,
        prices,
        _settings(),
        evaluation_start=dates[31],
        evaluation_end=dates[31],
    )

    assert tuple(row for row in full.origins if row.delivery_date == dates[31]) == subset.origins
    assert subset == repeated


@pytest.mark.parametrize(
    ("dates_transform", "prices_transform", "message"),
    [
        (
            lambda dates: dates,
            lambda prices: prices[:, :-1],
            "exactly 48 intervals",
        ),
        (
            lambda dates: dates[:20] + dates[21:],
            lambda prices: np.concatenate((prices[:20], prices[21:])),
            "strictly consecutive",
        ),
    ],
)
def test_rejects_incomplete_daily_history(
    dates_transform: Callable[[tuple[date, ...]], tuple[date, ...]],
    prices_transform: Callable[[np.ndarray], np.ndarray],
    message: str,
) -> None:
    """Reject missing days and 47-slot days in fixed calibration windows."""
    dates, prices = _history()
    transformed_dates = dates_transform(dates)
    transformed_prices = prices_transform(prices)
    with pytest.raises(ValueError, match=message):
        backtest_price_paths(transformed_dates, transformed_prices, _settings())


@pytest.mark.parametrize("invalid_price", [0.0, 1_000.01])
def test_rejects_observed_prices_outside_configured_bounds(invalid_price: float) -> None:
    """Prevent comparisons across inconsistent observed and simulated price ranges."""
    dates, prices = _history()
    prices[0, 0] = invalid_price
    with pytest.raises(ValueError, match="configured price bounds"):
        backtest_price_paths(dates, prices, _settings())


def test_purchase_loss_uses_same_quantity_and_reference_for_every_path() -> None:
    """Apply yen conversion and uniform volume once to cumulative losses against the prior day."""
    reference = np.full(48, 10.0)
    paths = np.vstack((np.full(48, 11.0), np.full(48, 9.5)))
    quantity = 2.0

    assert cumulative_purchase_cost_yen(reference, quantity) == 960_000.0
    assert np.array_equal(
        cumulative_purchase_losses_yen(paths, reference, quantity),
        np.asarray([96_000.0, -48_000.0]),
    )


def test_settings_reject_noncanonical_process_order() -> None:
    """Reject seed mappings dependent on model order."""
    settings = _settings()
    with pytest.raises(ValueError, match="canonical five-model order"):
        replace(settings, processes=tuple(reversed(PATH_PROCESS_NAMES)))


def test_summarizes_daily_cumulative_loss_by_model_and_confidence() -> None:
    """Summarize daily loss exceedances, tests, coverage and ES residuals by method."""
    dates, prices = _history()
    backtest = backtest_price_paths(
        dates,
        prices,
        _settings(),
        evaluation_start=dates[30],
        evaluation_end=dates[34],
    )
    summaries = summarize_path_backtest(backtest)

    assert [(row.model, row.confidence_level) for row in summaries] == [
        (model, confidence_level)
        for model in PATH_PROCESS_NAMES
        for confidence_level in (0.95, 0.99)
    ]
    for summary in summaries:
        matching = [
            (origin, estimate)
            for origin in backtest.origins
            for estimate in origin.estimates
            if origin.model == summary.model
            and estimate.confidence_level == summary.confidence_level
        ]
        exceedance_rows = [
            (origin, estimate)
            for origin, estimate in matching
            if origin.realized_loss_yen > estimate.var_yen
        ]
        assert summary.observations == 5
        assert summary.exceedances == len(exceedance_rows)
        assert summary.exceedance_rate == pytest.approx(len(exceedance_rows) / 5)
        assert summary.kupiec.observations == 5
        assert summary.kupiec.exceedances == summary.exceedances
        assert 0.0 <= summary.mean_pointwise_interval_coverage_rate <= 1.0
        if exceedance_rows:
            expected_residual = np.mean(
                [
                    origin.realized_loss_yen - estimate.expected_shortfall_yen
                    for origin, estimate in exceedance_rows
                ]
            )
            assert summary.mean_es_residual_on_exceedance_yen == pytest.approx(expected_residual)
        else:
            assert summary.mean_es_residual_on_exceedance_yen is None


def test_summary_requires_two_origins_for_coverage_tests() -> None:
    """
    Reject one-day summaries where binomial likelihood and transitions cannot be assessed together.
    """
    dates, prices = _history()
    backtest = backtest_price_paths(
        dates,
        prices,
        _settings(),
        evaluation_start=dates[30],
        evaluation_end=dates[30],
    )
    with pytest.raises(ValueError, match="at least two origins"):
        summarize_path_backtest(backtest)


def test_period_diagnostics_preserve_counts_and_missing_correlations() -> None:
    dates, prices = _history()
    backtest = backtest_price_paths(
        dates, prices, _settings(), evaluation_start=dates[30], evaluation_end=dates[30]
    )
    origin = backtest.origins[-1]
    first = replace(
        origin,
        delivery_date=date(2025, 12, 31),
        mean_offdiagonal_correlation=None,
        valid_correlation_pairs=0,
        forecast_spike_probability=0.1,
        is_realized_spike=False,
    )
    second = replace(
        origin,
        delivery_date=date(2026, 1, 1),
        mean_offdiagonal_correlation=0.7,
        valid_correlation_pairs=1128,
        forecast_spike_probability=0.3,
        is_realized_spike=True,
    )
    summaries = summarize_path_periods(RollingPathBacktest((first, second)))
    assert len(summaries) == 8
    all_period = next(
        row for row in summaries if row.period_kind == "all" and row.confidence_level == 0.95
    )
    winter = next(
        row for row in summaries if row.period == "winter" and row.confidence_level == 0.95
    )
    assert all_period.observations == winter.observations == 2
    assert all_period.mean_offdiagonal_correlation == 0.7
    assert all_period.correlation_origins == 1
    assert all_period.min_valid_correlation_pairs == 0
    assert all_period.mean_forecast_spike_probability == pytest.approx(0.2)
    assert all_period.realized_spike_rate == 0.5
    quarter = next(
        row for row in summaries if row.period == "2025-Q4" and row.confidence_level == 0.95
    )
    assert quarter.observations == 1
    assert quarter.mean_offdiagonal_correlation is None
    assert quarter.correlation_origins == 0

    rows, _ = flatten_path_backtest(
        RollingPathBacktest((first,)), {first.delivery_date: tuple(prices[30])}
    )
    assert rows[0].variogram_score_yen_per_kwh == first.variogram_score_yen_per_kwh
    assert rows[0].forecast_spike_probability == 0.1
    assert rows[0].mean_offdiagonal_correlation is None
