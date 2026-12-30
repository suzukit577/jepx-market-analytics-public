"""Check multi-origin execution, per-origin metrics and paired daily losses."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from jepx_market_analytics.forecasting import rolling, rolling_artifacts, rolling_evaluation
from jepx_market_analytics.forecasting.config import ForecastModels
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginPlan


def _dataset(day_count: int) -> ForecastDataset:
    """Build synthetic dates shared by naive forecasts and a stub runner."""
    dates = tuple(date(2025, 1, 1) + timedelta(days=index) for index in range(day_count))
    day = np.arange(day_count, dtype=np.float64)[:, np.newaxis]
    slot = np.arange(48, dtype=np.float64)[np.newaxis, :]
    targets = day + slot / 48.0
    base = np.empty((day_count, 48, 2), dtype=np.float64)
    base[:, :, 0] = targets - 1.0
    base[:, :, 1] = targets - 7.0
    return ForecastDataset(
        dates=dates,
        base_features=base,
        topology_features=np.zeros((day_count, 0), dtype=np.float64),
        fundamental_features=np.zeros((day_count, 48, 0), dtype=np.float64),
        targets=targets,
        base_feature_names=("target_price_lag_1d", "target_price_lag_7d"),
        topology_feature_names=(),
        fundamental_feature_names=(),
    )


def _models() -> ForecastModels:
    """Return minimal deterministic model settings for the runner contract."""
    return ForecastModels(
        random_seed=42,
        random_seeds=[42, 43, 44],
        tree_iterations=2,
        neural_epochs=2,
        early_stopping_patience=1,
        batch_size=8,
        learning_rate=0.001,
        hidden_size=8,
        quantiles=[0.1, 0.5, 0.9],
        refit_on_validation=True,
    )


def _fake_model_comparison(
    dataset: ForecastDataset,
    training_mask: NDArray[np.bool_],
    validation_mask: NDArray[np.bool_],
    evaluation_mask: NDArray[np.bool_],
    models: ForecastModels,
    **options: bool,
) -> list[ModelForecast]:
    """Check temporal boundaries and return perfect and constant-error forecasts."""
    del models, options
    assert np.flatnonzero(training_mask)[-1] < np.flatnonzero(validation_mask)[0]
    assert np.flatnonzero(validation_mask)[-1] < np.flatnonzero(evaluation_mask)[0]
    actual = dataset.targets[evaluation_mask]
    return [
        ModelForecast("perfect", actual.copy(), None, 0.0, False),
        ModelForecast("worse", actual + 2.0, None, 0.0, False),
    ]


def test_rolling_runner_returns_metrics_for_every_model_and_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use the same models and exclude future information at every origin."""
    monkeypatch.setattr(rolling, "fit_model_comparison", _fake_model_comparison)
    plan = RollingOriginPlan(14, 3, 3, 3, 2)

    comparison = rolling.fit_rolling_origin_comparison(
        _dataset(23),
        plan,
        _models(),
        include_topology_variant=False,
        include_fundamental_variant=False,
    )

    assert comparison.model_names == (
        "naive_previous_day",
        "naive_previous_week",
        "naive_seasonal_median",
        "perfect",
        "worse",
    )
    assert len(comparison.origins) == 2
    for origin_index, origin in enumerate(comparison.origins):
        assert origin.split.origin_index == origin_index
        assert len(origin.metrics) == len(comparison.model_names)
        perfect = next(metric for metric in origin.metrics if metric.model_name == "perfect")
        worse = next(metric for metric in origin.metrics if metric.model_name == "worse")
        assert perfect.mae_yen_per_kwh == pytest.approx(0.0)
        assert worse.mae_yen_per_kwh == pytest.approx(2.0)

    predictions = rolling_artifacts.rolling_prediction_rows(comparison)
    stability = rolling_artifacts.summarize_model_stability(comparison)
    assert len(predictions) == 2 * len(comparison.model_names) * 3 * 48
    assert all(row.origin_count == 2 for row in stability)
    assert next(row for row in stability if row.model_name == "perfect").best_origin_count == 2


def test_rolling_loss_comparison_uses_paired_daily_blocks_and_seed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Aggregate 48 slots by day and reproduce the interval for candidate minus baseline loss."""
    monkeypatch.setattr(rolling, "fit_model_comparison", _fake_model_comparison)
    comparison = rolling.fit_rolling_origin_comparison(
        _dataset(23),
        RollingOriginPlan(14, 3, 3, 3, 2),
        _models(),
        include_topology_variant=False,
        include_fundamental_variant=False,
    )

    first = rolling_evaluation.compare_rolling_forecast_losses(
        comparison,
        "perfect",
        candidate_models=("worse",),
        block_length_days=2,
        bootstrap_resamples=200,
        random_seed=19,
    )
    second = rolling_evaluation.compare_rolling_forecast_losses(
        comparison,
        "perfect",
        candidate_models=("worse",),
        block_length_days=2,
        bootstrap_resamples=200,
        random_seed=19,
    )

    assert first == second
    assert first[0].evaluation_days == 6
    assert first[0].reference_mean_loss == pytest.approx(0.0)
    assert first[0].candidate_mean_loss == pytest.approx(2.0)
    assert first[0].mean_candidate_minus_reference == pytest.approx(2.0)
    assert first[0].confidence_lower == pytest.approx(2.0)
    assert first[0].confidence_upper == pytest.approx(2.0)


def test_paired_loss_inference_rejects_overlapping_evaluation_days(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Allow overlapping observations only in individual fold scores and block pooled inference."""
    monkeypatch.setattr(rolling, "fit_model_comparison", _fake_model_comparison)
    comparison = rolling.fit_rolling_origin_comparison(
        _dataset(23),
        RollingOriginPlan(14, 2, 4, 2, 2, allow_overlapping_evaluation=True),
        _models(),
        include_topology_variant=False,
        include_fundamental_variant=False,
    )

    with pytest.raises(ValueError, match="non-overlapping"):
        rolling_evaluation.compare_rolling_forecast_losses(
            comparison,
            "perfect",
            candidate_models=("worse",),
            block_length_days=2,
            bootstrap_resamples=100,
        )
