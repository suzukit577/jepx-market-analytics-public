"""Test rolling forecast date boundaries and training windows."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginPlan
from jepx_market_analytics.forecasting.splits import build_rolling_origin_splits


def _dataset(day_count: int) -> ForecastDataset:
    """Build minimal daily forecast data for date boundary checks."""
    dates = tuple(date(2025, 1, 1) + timedelta(days=index) for index in range(day_count))
    return ForecastDataset(
        dates=dates,
        base_features=np.zeros((day_count, 48, 2), dtype=np.float64),
        topology_features=np.zeros((day_count, 0), dtype=np.float64),
        fundamental_features=np.zeros((day_count, 48, 0), dtype=np.float64),
        targets=np.zeros((day_count, 48), dtype=np.float64),
        base_feature_names=("target_price_lag_1d", "target_price_lag_7d"),
        topology_feature_names=(),
        fundamental_feature_names=(),
    )


def test_expanding_rolling_origins_grow_only_the_training_past() -> None:
    """Keep the first date fixed and advance the training end in expanding windows."""
    plan = RollingOriginPlan(
        initial_training_days=10,
        validation_days=3,
        evaluation_days=2,
        step_days=2,
        origin_count=3,
        training_window="expanding",
    )

    splits = build_rolling_origin_splits(_dataset(19), plan)

    assert [np.count_nonzero(split.training_mask) for split in splits] == [10, 12, 14]
    assert [split.training_start for split in splits] == [date(2025, 1, 1)] * 3
    assert [split.evaluation_start for split in splits] == [
        date(2025, 1, 14),
        date(2025, 1, 16),
        date(2025, 1, 18),
    ]
    assert not splits[0].training_mask.flags.writeable


def test_sliding_rolling_origins_keep_training_day_count_fixed() -> None:
    """Drop older days to maintain constant training length in sliding windows."""
    plan = RollingOriginPlan(
        initial_training_days=10,
        validation_days=3,
        evaluation_days=2,
        step_days=2,
        origin_count=3,
        training_window="sliding",
    )

    splits = build_rolling_origin_splits(_dataset(19), plan)

    assert [np.count_nonzero(split.training_mask) for split in splits] == [10, 10, 10]
    assert [split.training_start for split in splits] == [
        date(2025, 1, 1),
        date(2025, 1, 3),
        date(2025, 1, 5),
    ]
    assert all(
        not np.any(split.training_mask & split.validation_mask)
        and not np.any(split.training_mask & split.evaluation_mask)
        and not np.any(split.validation_mask & split.evaluation_mask)
        for split in splits
    )


def test_rolling_plan_rejects_implicit_evaluation_overlap() -> None:
    """Reject reuse of evaluation periods unless explicitly enabled."""
    with pytest.raises(ValueError, match="overlap"):
        RollingOriginPlan(
            initial_training_days=10,
            validation_days=3,
            evaluation_days=4,
            step_days=2,
            origin_count=2,
        )


def test_rolling_plan_allows_explicit_evaluation_overlap() -> None:
    """Build splits restricted to fold-level scoring when overlap is requested."""
    plan = RollingOriginPlan(
        initial_training_days=10,
        validation_days=3,
        evaluation_days=4,
        step_days=2,
        origin_count=2,
        allow_overlapping_evaluation=True,
    )

    splits = build_rolling_origin_splits(_dataset(19), plan)

    assert len(splits) == 2
    assert np.count_nonzero(splits[0].evaluation_mask & splits[1].evaluation_mask) == 2


def test_rolling_splits_reject_insufficient_or_unordered_dates() -> None:
    """Explain insufficient or reversed dates before model fitting."""
    plan = RollingOriginPlan(10, 3, 2, 2, 3)
    with pytest.raises(ValueError, match="required=19"):
        build_rolling_origin_splits(_dataset(18), plan)

    dataset = _dataset(19)
    reversed_dataset = ForecastDataset(
        dates=(dataset.dates[1], dataset.dates[0], *dataset.dates[2:]),
        base_features=dataset.base_features,
        topology_features=dataset.topology_features,
        fundamental_features=dataset.fundamental_features,
        targets=dataset.targets,
        base_feature_names=dataset.base_feature_names,
        topology_feature_names=dataset.topology_feature_names,
        fundamental_feature_names=dataset.fundamental_feature_names,
    )
    with pytest.raises(ValueError, match="strictly increasing"):
        build_rolling_origin_splits(reversed_dataset, plan)
