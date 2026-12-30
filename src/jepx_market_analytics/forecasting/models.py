"""Implement naive, linear and gradient boosting forecasts for day-ahead prices."""

from __future__ import annotations

from datetime import date
from time import perf_counter
from typing import Any

import numpy as np
from lightgbm import LGBMRegressor, early_stopping
from numpy.typing import NDArray
from sklearn.linear_model import Ridge  # type: ignore[import-untyped]
from sklearn.pipeline import make_pipeline  # type: ignore[import-untyped]
from sklearn.preprocessing import StandardScaler  # type: ignore[import-untyped]

from jepx_market_analytics.forecasting.contracts import ModelForecast


def _reshape_daily(values: NDArray[np.float64], day_count: int) -> NDArray[np.float64]:
    """Reshape a single prediction column into days of 48 slots."""
    return np.asarray(values, dtype=np.float64).reshape(day_count, 48)


def build_naive_forecasts(
    evaluation_dates: tuple[date, ...],
    evaluation_features: NDArray[np.float64],
    feature_names: tuple[str, ...],
    training_dates: tuple[date, ...],
    training_targets: NDArray[np.float64],
) -> tuple[ModelForecast, ...]:
    """Build prior-day, prior-week and weekday median baselines."""
    index_by_name = {name: index for index, name in enumerate(feature_names)}
    previous_day = evaluation_features[:, :, index_by_name["target_price_lag_1d"]]
    previous_week = evaluation_features[:, :, index_by_name["target_price_lag_7d"]]

    seasonal = np.empty((len(evaluation_dates), 48), dtype=np.float64)
    for day_index, current_date in enumerate(evaluation_dates):
        candidates = np.asarray(
            [
                training_targets[index]
                for index, training_date in enumerate(training_dates)
                if training_date.weekday() == current_date.weekday()
            ]
        )
        if not len(candidates):
            raise ValueError("Seasonal naive forecast has no matching training weekday.")
        # Estimate a robust weekday median using matching training weekdays only.
        seasonal[day_index] = np.median(candidates, axis=0)

    return (
        ModelForecast("naive_previous_day", previous_day, None, 0.0, False),
        ModelForecast("naive_previous_week", previous_week, None, 0.0, False),
        ModelForecast("naive_seasonal_median", seasonal, None, 0.0, False),
    )


def fit_ridge(
    name: str,
    training_features: NDArray[np.float64],
    training_targets: NDArray[np.float64],
    validation_features: NDArray[np.float64],
    validation_targets: NDArray[np.float64],
    evaluation_features: NDArray[np.float64],
    *,
    refit_on_validation: bool,
    uses_topology: bool,
    input_feature_names: tuple[str, ...] = (),
    dropped_nonfinite_feature_names: tuple[str, ...] = (),
    dropped_constant_feature_names: tuple[str, ...] = (),
    out_of_training_range_feature_names: tuple[str, ...] = (),
) -> ModelForecast:
    """Fit standardized Ridge regression on all development data after selection."""
    started = perf_counter()
    if refit_on_validation:
        training_features = np.concatenate((training_features, validation_features), axis=0)
        training_targets = np.concatenate((training_targets, validation_targets), axis=0)
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(training_features, training_targets)
    point = model.predict(evaluation_features)
    return ModelForecast(
        name,
        _reshape_daily(point, len(point) // 48),
        None,
        perf_counter() - started,
        uses_topology,
        input_feature_names,
        dropped_nonfinite_feature_names,
        dropped_constant_feature_names,
        out_of_training_range_feature_names,
    )


def fit_lightgbm(
    name: str,
    training_features: NDArray[np.float64],
    training_targets: NDArray[np.float64],
    validation_features: NDArray[np.float64],
    validation_targets: NDArray[np.float64],
    evaluation_features: NDArray[np.float64],
    *,
    iterations: int,
    random_seed: int,
    quantile_levels: tuple[float, ...],
    refit_on_validation: bool,
    uses_topology: bool,
    input_feature_names: tuple[str, ...] = (),
    dropped_nonfinite_feature_names: tuple[str, ...] = (),
    dropped_constant_feature_names: tuple[str, ...] = (),
    out_of_training_range_feature_names: tuple[str, ...] = (),
) -> ModelForecast:
    """Fit conditional quantiles on shared features and return the median as the point forecast."""
    started = perf_counter()
    # Use contiguous float32 at the NumPy 2 and LightGBM boundary to avoid data-dependent native
    # instability.
    training_matrix = np.ascontiguousarray(training_features, dtype=np.float32)
    training_target = np.ascontiguousarray(training_targets, dtype=np.float32)
    validation_matrix = np.ascontiguousarray(validation_features, dtype=np.float32)
    validation_target = np.ascontiguousarray(validation_targets, dtype=np.float32)
    evaluation_matrix = np.ascontiguousarray(evaluation_features, dtype=np.float32)
    common: dict[str, Any] = {
        "n_estimators": iterations,
        "learning_rate": 0.03,
        "num_leaves": 31,
        "min_child_samples": 40,
        "colsample_bytree": 0.9,
        "reg_lambda": 1.0,
        "random_state": random_seed,
        "n_jobs": 1,
        "verbosity": -1,
        "deterministic": True,
        "force_col_wise": True,
    }

    def fit_one(objective: str, *, alpha: float | None = None) -> LGBMRegressor:
        """
        Select iterations on validation data and optionally refit all development data for that
        count.
        """
        options = dict(common)
        if alpha is not None:
            options["alpha"] = alpha
        candidate = LGBMRegressor(objective=objective, **options)
        candidate.fit(
            training_matrix,
            training_target,
            eval_X=(validation_matrix,),
            eval_y=(validation_target,),
            callbacks=[early_stopping(30, verbose=False)],
        )
        if not refit_on_validation:
            return candidate
        selected_iterations = candidate.best_iteration_ or iterations
        options["n_estimators"] = selected_iterations
        final = LGBMRegressor(objective=objective, **options)
        final.fit(
            np.concatenate((training_matrix, validation_matrix), axis=0),
            np.concatenate((training_target, validation_target), axis=0),
        )
        return final

    quantile_predictions: list[NDArray[np.float64]] = []
    for level in quantile_levels:
        model = fit_one("quantile", alpha=level)
        quantile_predictions.append(np.asarray(model.predict(evaluation_matrix)))
    quantiles = np.column_stack(quantile_predictions).reshape(
        len(evaluation_matrix) // 48,
        48,
        len(quantile_levels),
    )
    median_index = quantile_levels.index(0.5)
    return ModelForecast(
        name,
        quantiles[:, :, median_index],
        quantiles,
        perf_counter() - started,
        uses_topology,
        input_feature_names,
        dropped_nonfinite_feature_names,
        dropped_constant_feature_names,
        out_of_training_range_feature_names,
    )
