"""複数ローリング起点の時間境界と学習窓方式を検査する"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginPlan
from jepx_market_analytics.forecasting.splits import build_rolling_origin_splits


def _dataset(day_count: int) -> ForecastDataset:
    """日付境界だけを検査するための最小の日次予測データを作る"""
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
    """expanding窓では先頭を固定し、各起点で学習終了日だけを進める"""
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
    """sliding窓では古い日を落とし、各起点の学習日数を一定に保つ"""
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
    """評価期間を再利用する設計は明示的に許可しない限り拒否する"""
    with pytest.raises(ValueError, match="overlap"):
        RollingOriginPlan(
            initial_training_days=10,
            validation_days=3,
            evaluation_days=4,
            step_days=2,
            origin_count=2,
        )


def test_rolling_plan_allows_explicit_evaluation_overlap() -> None:
    """重複利用を指定した場合はfold別評価だけに使える分割を構築する"""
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
    """要求日数不足と日付逆転を、モデル学習より前に原因付きで止める"""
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
