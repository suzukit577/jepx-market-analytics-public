"""Check input requirements and ranks across forecast origins."""

from datetime import date, timedelta

import numpy as np
import pytest

from jepx_market_analytics.forecasting.rolling_artifacts import summarize_model_stability
from jepx_market_analytics.forecasting.rolling_contracts import (
    RollingForecastComparison,
    RollingOriginEvaluation,
    RollingOriginMetrics,
    RollingOriginPlan,
    RollingOriginSplit,
)


def _metric(origin_index: int, model_name: str, mae: float) -> RollingOriginMetrics:
    """Create one row with dates and point forecast metrics for ranking."""
    start = date(2025, 1, 1) + timedelta(days=origin_index * 3)
    return RollingOriginMetrics(
        origin_index=origin_index,
        training_start=start,
        training_end=start,
        validation_start=start + timedelta(days=1),
        validation_end=start + timedelta(days=1),
        evaluation_start=start + timedelta(days=2),
        evaluation_end=start + timedelta(days=2),
        model_name=model_name,
        uses_topology=False,
        mae_yen_per_kwh=mae,
        rmse_yen_per_kwh=mae,
        spike_mae_yen_per_kwh=None,
        mean_pinball_loss=None,
        central_interval_coverage=None,
        central_interval_mean_width_yen_per_kwh=None,
        quantile_crossing_rate=None,
        fit_seconds=0.0,
    )


def _origin(
    origin_index: int,
    metrics: tuple[RollingOriginMetrics, ...],
) -> RollingOriginEvaluation:
    """Build a single origin with empty arrays for fields unrelated to ranking."""
    start = date(2025, 1, 1) + timedelta(days=origin_index * 3)
    mask = np.asarray([True], dtype=np.bool_)
    split = RollingOriginSplit(
        origin_index=origin_index,
        training_window="expanding",
        training_start=start,
        training_end=start,
        validation_start=start + timedelta(days=1),
        validation_end=start + timedelta(days=1),
        evaluation_start=start + timedelta(days=2),
        evaluation_end=start + timedelta(days=2),
        training_mask=mask,
        validation_mask=mask,
        evaluation_mask=mask,
    )
    return RollingOriginEvaluation(
        split=split,
        evaluation_dates=(),
        actual=np.empty((0, 48), dtype=np.float64),
        forecasts=(),
        metrics=metrics,
        spike_threshold_yen_per_kwh=0.0,
    )


def test_model_stability_assigns_the_same_rank_to_equal_mae() -> None:
    """Assign equal ranks on equal MAE regardless of names."""
    plan = RollingOriginPlan(1, 1, 1, 1, 2)
    comparison = RollingForecastComparison(
        plan=plan,
        model_names=("model_a", "model_b", "model_c"),
        origins=(
            _origin(
                0,
                (
                    _metric(0, "model_a", 1.0),
                    _metric(0, "model_b", 1.0),
                    _metric(0, "model_c", 2.0),
                ),
            ),
            _origin(
                1,
                (
                    _metric(1, "model_a", 3.0),
                    _metric(1, "model_b", 2.0),
                    _metric(1, "model_c", 1.0),
                ),
            ),
        ),
    )

    summaries = {row.model_name: row for row in summarize_model_stability(comparison)}

    assert summaries["model_a"].best_origin_count == 1
    assert summaries["model_b"].best_origin_count == 1
    assert summaries["model_a"].minimum_rank == 1
    assert summaries["model_b"].minimum_rank == 1
    assert summaries["model_c"].maximum_rank == 3


def test_model_stability_rejects_missing_or_duplicated_models() -> None:
    """Exclude folds with inconsistent model sets from rank stability summaries."""
    comparison = RollingForecastComparison(
        plan=RollingOriginPlan(1, 1, 1, 1, 1),
        model_names=("model_a", "model_b"),
        origins=(
            _origin(
                0,
                (
                    _metric(0, "model_a", 1.0),
                    _metric(0, "model_a", 2.0),
                ),
            ),
        ),
    )

    with pytest.raises(ValueError, match="exactly once"):
        summarize_model_stability(comparison)
