"""翌日予測の学習・検証・評価期間を時間順に分割する"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.rolling_contracts import (
    RollingOriginPlan,
    RollingOriginSplit,
)


def _date_mask(dates: tuple[date, ...], start: date, end: date) -> NDArray[np.bool_]:
    """両端を含む時間順の期間だけを選ぶ真偽配列を返す"""
    return np.asarray([start <= current <= end for current in dates], dtype=np.bool_)


def split_forecast_dataset(
    dataset: ForecastDataset,
    training_end: date,
    validation_end: date,
    evaluation_end: date,
    *,
    training_start: date | None = None,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_]]:
    """学習、検証、最終評価を重複しない日付区間へ分ける"""
    first_training_date = dataset.dates[0] if training_start is None else training_start
    training = _date_mask(dataset.dates, first_training_date, training_end)
    validation = _date_mask(
        dataset.dates,
        training_end + timedelta(days=1),
        validation_end,
    )
    evaluation = _date_mask(
        dataset.dates,
        validation_end + timedelta(days=1),
        evaluation_end,
    )
    if not training.any() or not validation.any() or not evaluation.any():
        raise ValueError("Forecast split must contain training, validation, and evaluation days.")
    if (
        np.any(training & validation)
        or np.any(training & evaluation)
        or np.any(validation & evaluation)
    ):
        raise AssertionError("Forecast date splits overlap.")
    return training, validation, evaluation


def selected_dates(dates: tuple[date, ...], mask: NDArray[np.bool_]) -> tuple[date, ...]:
    """真偽配列に対応する日付を元の時間順のまま返す"""
    return tuple(current for current, selected in zip(dates, mask, strict=True) if selected)


def _validate_dataset_dates(dates: tuple[date, ...]) -> None:
    """日付の重複や逆転で時間順検証の意味が変わることを防ぐ"""
    if not dates:
        raise ValueError("Rolling-origin evaluation requires at least one forecast date.")
    if any(left >= right for left, right in zip(dates, dates[1:], strict=False)):
        raise ValueError("Forecast dates must be unique and strictly increasing.")


def build_rolling_origin_splits(
    dataset: ForecastDataset,
    plan: RollingOriginPlan,
) -> tuple[RollingOriginSplit, ...]:
    """有効な予測日を単位として複数の時間順分割を構築する

    expandingでは先頭日を固定して学習標本を増やし、slidingでは学習日数を固定して
    開始日を進める。検証期間は各評価期間の直前に置き、評価実績を学習へ混ぜない
    """
    dates = dataset.dates
    _validate_dataset_dates(dates)
    sample_counts = (
        len(dataset.base_features),
        len(dataset.topology_features),
        len(dataset.fundamental_features),
        len(dataset.targets),
    )
    if any(count != len(dates) for count in sample_counts):
        raise ValueError("Forecast dataset arrays must share the date dimension.")
    final_offset = (plan.origin_count - 1) * plan.step_days
    required_days = (
        plan.initial_training_days + final_offset + plan.validation_days + plan.evaluation_days
    )
    if required_days > len(dates):
        raise ValueError(
            "Rolling-origin plan requires more forecast days than the dataset provides: "
            f"required={required_days}, available={len(dates)}."
        )

    splits: list[RollingOriginSplit] = []
    prior_evaluation_dates: set[date] = set()
    for origin_index in range(plan.origin_count):
        offset = origin_index * plan.step_days
        training_start_index = 0 if plan.training_window == "expanding" else offset
        training_stop = plan.initial_training_days + offset
        validation_stop = training_stop + plan.validation_days
        evaluation_stop = validation_stop + plan.evaluation_days
        evaluation_dates = set(dates[validation_stop:evaluation_stop])
        if evaluation_dates & prior_evaluation_dates and not plan.allow_overlapping_evaluation:
            raise AssertionError("Rolling-origin evaluation periods overlap unexpectedly.")
        prior_evaluation_dates.update(evaluation_dates)

        # 単一起点と同じ分割関数を通し、期間境界の不変条件を2経路で実装しない
        training_mask, validation_mask, evaluation_mask = split_forecast_dataset(
            dataset,
            dates[training_stop - 1],
            dates[validation_stop - 1],
            dates[evaluation_stop - 1],
            training_start=dates[training_start_index],
        )
        for mask in (training_mask, validation_mask, evaluation_mask):
            mask.flags.writeable = False
        splits.append(
            RollingOriginSplit(
                origin_index=origin_index,
                training_window=plan.training_window,
                training_start=dates[training_start_index],
                training_end=dates[training_stop - 1],
                validation_start=dates[training_stop],
                validation_end=dates[validation_stop - 1],
                evaluation_start=dates[validation_stop],
                evaluation_end=dates[evaluation_stop - 1],
                training_mask=training_mask,
                validation_mask=validation_mask,
                evaluation_mask=evaluation_mask,
            )
        )
    return tuple(splits)
