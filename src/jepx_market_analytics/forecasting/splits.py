"""Split day-ahead training, validation and evaluation periods chronologically."""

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
    """Return a boolean mask for an ordered interval including both endpoints."""
    return np.asarray([start <= current <= end for current in dates], dtype=np.bool_)


def split_forecast_dataset(
    dataset: ForecastDataset,
    training_end: date,
    validation_end: date,
    evaluation_end: date,
    *,
    training_start: date | None = None,
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_]]:
    """Assign training, validation and final evaluation to disjoint date ranges."""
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
    """Return dates selected by a boolean mask in their original order."""
    return tuple(current for current, selected in zip(dates, mask, strict=True) if selected)


def _validate_dataset_dates(dates: tuple[date, ...]) -> None:
    """Prevent duplicate or reversed dates from invalidating chronological checks."""
    if not dates:
        raise ValueError("Rolling-origin evaluation requires at least one forecast date.")
    if any(left >= right for left, right in zip(dates, dates[1:], strict=False)):
        raise ValueError("Forecast dates must be unique and strictly increasing.")


def build_rolling_origin_splits(
    dataset: ForecastDataset,
    plan: RollingOriginPlan,
) -> tuple[RollingOriginSplit, ...]:
    """Build chronological splits over eligible forecast dates.

    Expanding windows fix the first date and add training samples. Sliding windows advance
    the start at fixed length. Validation immediately precedes evaluation, keeping outcomes
    out of training.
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

        # Reuse the single-origin split function to enforce period boundaries in one place.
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
