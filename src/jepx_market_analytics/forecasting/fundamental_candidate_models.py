"""Train model candidates for the fundamentals comparison."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
from lightgbm import LGBMRegressor, early_stopping
from numpy.typing import NDArray
from sklearn.linear_model import Ridge  # type: ignore[import-untyped]
from sklearn.pipeline import make_pipeline  # type: ignore[import-untyped]
from sklearn.preprocessing import StandardScaler  # type: ignore[import-untyped]

from jepx_market_analytics.forecasting.config import ForecastModels
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.fundamental_study_config import (
    FundamentalStudySelection,
    LightgbmCandidate,
    MlpCandidate,
    StudyModelName,
)
from jepx_market_analytics.forecasting.neural import fit_mlp, fit_mlp_ensemble
from jepx_market_analytics.forecasting.neural_training import NeuralSettings
from jepx_market_analytics.forecasting.preprocessing import PreparedTabularInputs

type CandidateDefinition = tuple[str, dict[str, object], object]


def _ridge_point(
    inputs: PreparedTabularInputs,
    training_y: NDArray[np.float64],
    validation_y: NDArray[np.float64],
    alpha: float,
) -> NDArray[np.float64]:
    """Fit all development data with fixed regularization and predict evaluation points."""
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    model.fit(
        np.concatenate((inputs.training, inputs.validation), axis=0),
        np.concatenate((training_y, validation_y), axis=0),
    )
    return np.asarray(model.predict(inputs.evaluation), dtype=np.float64)


def _lightgbm_point(
    inputs: PreparedTabularInputs,
    training_y: NDArray[np.float64],
    validation_y: NDArray[np.float64],
    candidate: LightgbmCandidate,
    random_seed: int,
) -> NDArray[np.float64]:
    """
    Select iteration count on validation data and refit the median model on all development data.
    """
    options: dict[str, Any] = {
        "objective": "quantile",
        "alpha": 0.5,
        "n_estimators": candidate.n_estimators,
        "learning_rate": candidate.learning_rate,
        "num_leaves": candidate.num_leaves,
        "min_child_samples": candidate.min_child_samples,
        "colsample_bytree": candidate.feature_fraction,
        "reg_lambda": candidate.reg_lambda,
        "random_state": random_seed,
        "n_jobs": 1,
        "verbosity": -1,
        "deterministic": True,
        "force_col_wise": True,
    }
    training_x = np.ascontiguousarray(inputs.training, dtype=np.float32)
    validation_x = np.ascontiguousarray(inputs.validation, dtype=np.float32)
    evaluation_x = np.ascontiguousarray(inputs.evaluation, dtype=np.float32)
    candidate_model = LGBMRegressor(**options)
    candidate_model.fit(
        training_x,
        np.asarray(training_y, dtype=np.float32),
        eval_X=(validation_x,),
        eval_y=(np.asarray(validation_y, dtype=np.float32),),
        callbacks=[early_stopping(30, verbose=False)],
    )
    options["n_estimators"] = candidate_model.best_iteration_ or candidate.n_estimators
    final = LGBMRegressor(**options)
    final.fit(
        np.concatenate((training_x, validation_x), axis=0),
        np.asarray(np.concatenate((training_y, validation_y)), dtype=np.float32),
    )
    return np.asarray(final.predict(evaluation_x), dtype=np.float64)


def _mlp_settings(
    models: ForecastModels,
    candidate: MlpCandidate,
    random_seed: int,
) -> NeuralSettings:
    """Override only width and regularization in the shared training settings."""
    return NeuralSettings(
        epochs=models.neural_epochs,
        patience=models.early_stopping_patience,
        batch_size=models.batch_size,
        learning_rate=candidate.learning_rate,
        hidden_size=candidate.hidden_size,
        random_seed=random_seed,
        weight_decay=candidate.weight_decay,
    )


def _mlp_point(
    inputs: PreparedTabularInputs,
    training_y: NDArray[np.float64],
    validation_y: NDArray[np.float64],
    candidate: MlpCandidate,
    models: ForecastModels,
    *,
    ensemble: bool,
    model_name: str,
) -> ModelForecast:
    """Use one MLP seed for inner selection and a fixed set for outer evaluation."""
    settings = _mlp_settings(models, candidate, models.random_seed)
    if ensemble:
        return fit_mlp_ensemble(
            inputs.training,
            training_y,
            inputs.validation,
            validation_y,
            inputs.evaluation,
            random_seeds=tuple(models.random_seeds),
            quantile_levels=tuple(models.quantiles),
            settings=settings,
            refit_on_validation=True,
            model_name=model_name,
            input_feature_names=inputs.input_feature_names,
            dropped_nonfinite_feature_names=inputs.dropped_nonfinite_feature_names,
            dropped_constant_feature_names=inputs.dropped_constant_feature_names,
            out_of_training_range_feature_names=inputs.out_of_training_range_feature_names,
        )
    return fit_mlp(
        inputs.training,
        training_y,
        inputs.validation,
        validation_y,
        inputs.evaluation,
        quantile_levels=tuple(models.quantiles),
        settings=settings,
        refit_on_validation=True,
        model_name=model_name,
        input_feature_names=inputs.input_feature_names,
        dropped_nonfinite_feature_names=inputs.dropped_nonfinite_feature_names,
        dropped_constant_feature_names=inputs.dropped_constant_feature_names,
        out_of_training_range_feature_names=inputs.out_of_training_range_feature_names,
    )


def candidate_definitions(
    model_name: StudyModelName,
    selection: FundamentalStudySelection,
) -> tuple[CandidateDefinition, ...]:
    """Build candidates in configured order, favoring simpler options on ties."""
    if model_name == "ridge":
        return tuple(
            (f"alpha_{alpha:g}", {"alpha": float(alpha)}, float(alpha))
            for alpha in selection.ridge_alphas
        )
    candidates = (
        selection.lightgbm_candidates if model_name == "lightgbm" else selection.mlp_candidates
    )
    return tuple((candidate.name, candidate.model_dump(), candidate) for candidate in candidates)


def candidate_point(
    model_name: StudyModelName,
    candidate: object,
    inputs: PreparedTabularInputs,
    training_y: NDArray[np.float64],
    validation_y: NDArray[np.float64],
    models: ForecastModels,
) -> NDArray[np.float64]:
    """Convert inner candidates to a common point forecast array."""
    if model_name == "ridge":
        return _ridge_point(inputs, training_y, validation_y, cast(float, candidate))
    if model_name == "lightgbm":
        if not isinstance(candidate, LightgbmCandidate):
            raise TypeError("LightGBM candidate has an invalid type.")
        return _lightgbm_point(inputs, training_y, validation_y, candidate, models.random_seed)
    if not isinstance(candidate, MlpCandidate):
        raise TypeError("MLP candidate has an invalid type.")
    return _mlp_point(
        inputs,
        training_y,
        validation_y,
        candidate,
        models,
        ensemble=False,
        model_name="mlp_inner",
    ).point.reshape(-1)


def fit_selected_candidate(
    model_name: StudyModelName,
    candidate: object,
    inputs: PreparedTabularInputs,
    training_y: NDArray[np.float64],
    validation_y: NDArray[np.float64],
    models: ForecastModels,
    output_name: str,
) -> ModelForecast:
    """Refit the selected candidate on outer development data and predict the evaluation period."""
    if model_name == "mlp":
        if not isinstance(candidate, MlpCandidate):
            raise TypeError("Selected MLP candidate has an invalid type.")
        return _mlp_point(
            inputs,
            training_y,
            validation_y,
            candidate,
            models,
            ensemble=True,
            model_name=output_name,
        )
    if model_name == "ridge":
        point = _ridge_point(inputs, training_y, validation_y, cast(float, candidate))
    else:
        if not isinstance(candidate, LightgbmCandidate):
            raise TypeError("Selected LightGBM candidate has an invalid type.")
        point = _lightgbm_point(inputs, training_y, validation_y, candidate, models.random_seed)
    return ModelForecast(
        output_name,
        point.reshape(-1, 48),
        None,
        0.0,
        False,
        inputs.input_feature_names,
        inputs.dropped_nonfinite_feature_names,
        inputs.dropped_constant_feature_names,
        inputs.out_of_training_range_feature_names,
    )
