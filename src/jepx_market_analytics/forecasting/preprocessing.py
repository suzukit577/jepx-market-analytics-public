"""Share training-based feature preprocessing across forecast models."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.features import ForecastDataset

_MINIMUM_SCALE = 1e-8


@dataclass(frozen=True)
class PreparedTabularInputs:
    """Store diagnostics and consistently selected training, validation and evaluation columns."""

    training: NDArray[np.float64]
    validation: NDArray[np.float64]
    evaluation: NDArray[np.float64]
    input_feature_names: tuple[str, ...]
    dropped_nonfinite_feature_names: tuple[str, ...]
    dropped_constant_feature_names: tuple[str, ...]
    out_of_training_range_feature_names: tuple[str, ...]


@dataclass(frozen=True)
class FundamentalAvailability:
    """Store exogenous columns selected on training data and exclusion counts in days per period."""

    selected_feature_names: tuple[str, ...]
    dropped_nonfinite_feature_names: tuple[str, ...]
    dropped_constant_feature_names: tuple[str, ...]
    excluded_training_days: int
    excluded_validation_days: int
    excluded_evaluation_days: int


def prepare_tabular_inputs(
    training: NDArray[np.float64],
    validation: NDArray[np.float64],
    evaluation: NDArray[np.float64],
    feature_names: tuple[str, ...],
) -> PreparedTabularInputs:
    """Keep columns finite and variable in training across all periods."""
    if training.ndim != 2 or len(feature_names) != training.shape[1]:
        raise ValueError("Tabular feature names do not match the training matrix.")
    finite = np.all(np.isfinite(training), axis=0)
    scale = np.std(training, axis=0)
    varying = scale > _MINIMUM_SCALE
    selected = finite & varying
    if not np.any(selected):
        raise ValueError("Training data contain no finite, non-constant forecast features.")

    selected_validation = validation[:, selected]
    selected_evaluation = evaluation[:, selected]
    if not np.isfinite(selected_validation).all() or not np.isfinite(selected_evaluation).all():
        raise ValueError("Selected forecast features contain non-finite future observations.")

    training_minimum = np.min(training[:, selected], axis=0)
    training_maximum = np.max(training[:, selected], axis=0)
    outside = np.any(
        (selected_evaluation < training_minimum) | (selected_evaluation > training_maximum),
        axis=0,
    )
    selected_names = tuple(name for name, keep in zip(feature_names, selected, strict=True) if keep)
    return PreparedTabularInputs(
        training=training[:, selected],
        validation=selected_validation,
        evaluation=selected_evaluation,
        input_feature_names=selected_names,
        dropped_nonfinite_feature_names=tuple(
            name for name, keep in zip(feature_names, finite, strict=True) if not keep
        ),
        dropped_constant_feature_names=tuple(
            name
            for name, is_finite, is_varying in zip(feature_names, finite, varying, strict=True)
            if is_finite and not is_varying
        ),
        out_of_training_range_feature_names=tuple(
            name for name, is_outside in zip(selected_names, outside, strict=True) if is_outside
        ),
    )


def restrict_fundamentals_to_training_information(
    dataset: ForecastDataset,
    training_mask: NDArray[np.bool_],
    validation_mask: NDArray[np.bool_],
    evaluation_mask: NDArray[np.bool_],
) -> tuple[
    ForecastDataset,
    NDArray[np.bool_],
    NDArray[np.bool_],
    NDArray[np.bool_],
    FundamentalAvailability,
]:
    """
    Select available training features and align dates across methods when observations are missing.
    """
    values = dataset.fundamental_features
    names = dataset.fundamental_feature_names
    if values.shape[2] == 0:
        report = FundamentalAvailability((), (), (), 0, 0, 0)
        return dataset, training_mask, validation_mask, evaluation_mask, report

    training_values = values[training_mask].reshape(-1, values.shape[2])
    finite = np.all(np.isfinite(training_values), axis=0)
    varying = np.std(training_values, axis=0) > _MINIMUM_SCALE
    selected = finite & varying
    if not np.any(selected):
        raise ValueError("Training period contains no usable fundamental forecast features.")
    selected_values = values[:, :, selected]
    valid_days = np.all(np.isfinite(selected_values), axis=(1, 2))
    filtered = replace(
        dataset,
        dates=tuple(day for day, keep in zip(dataset.dates, valid_days, strict=True) if keep),
        base_features=dataset.base_features[valid_days],
        topology_features=dataset.topology_features[valid_days],
        fundamental_features=selected_values[valid_days],
        targets=dataset.targets[valid_days],
        fundamental_feature_names=tuple(
            name for name, keep in zip(names, selected, strict=True) if keep
        ),
    )
    report = FundamentalAvailability(
        selected_feature_names=filtered.fundamental_feature_names,
        dropped_nonfinite_feature_names=tuple(
            name for name, keep in zip(names, finite, strict=True) if not keep
        ),
        dropped_constant_feature_names=tuple(
            name
            for name, is_finite, is_varying in zip(names, finite, varying, strict=True)
            if is_finite and not is_varying
        ),
        excluded_training_days=int(np.count_nonzero(training_mask & ~valid_days)),
        excluded_validation_days=int(np.count_nonzero(validation_mask & ~valid_days)),
        excluded_evaluation_days=int(np.count_nonzero(evaluation_mask & ~valid_days)),
    )
    return (
        filtered,
        training_mask[valid_days],
        validation_mask[valid_days],
        evaluation_mask[valid_days],
        report,
    )
