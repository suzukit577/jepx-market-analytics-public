"""Choose model settings per recipe without using the outer evaluation period."""

from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.config import ForecastModels
from jepx_market_analytics.forecasting.fundamental_candidate_models import (
    candidate_definitions,
    candidate_point,
    fit_selected_candidate,
)
from jepx_market_analytics.forecasting.fundamental_contracts import (
    SelectionTrial,
    TunedForecast,
)
from jepx_market_analytics.forecasting.fundamental_optimization import (
    CandidateScore,
    optimize_candidates,
)
from jepx_market_analytics.forecasting.fundamental_recipes import FundamentalFeatureRecipe
from jepx_market_analytics.forecasting.fundamental_study_config import (
    FundamentalStudySelection,
    StudyModelName,
)
from jepx_market_analytics.forecasting.preprocessing import (
    PreparedTabularInputs,
    prepare_tabular_inputs,
)
from jepx_market_analytics.forecasting.rolling_contracts import RollingOriginSplit


@dataclass(frozen=True)
class InnerSplit:
    """Hold training, validation and scoring masks within the outer training interval."""

    index: int
    training_mask: NDArray[np.bool_]
    validation_mask: NDArray[np.bool_]
    evaluation_mask: NDArray[np.bool_]


@dataclass(frozen=True)
class PreparedInnerSplit:
    """Store processed features and targets shared by candidates."""

    inputs: PreparedTabularInputs
    training_y: NDArray[np.float64]
    validation_y: NDArray[np.float64]
    evaluation_y: NDArray[np.float64]


def build_inner_splits(
    outer_training_mask: NDArray[np.bool_],
    selection: FundamentalStudySelection,
) -> tuple[InnerSplit, ...]:
    """Place nonoverlapping inner scoring windows at the end of the outer training period."""
    outer_indices = np.flatnonzero(outer_training_mask)
    reserved = (
        (selection.inner_origin_count - 1) * selection.inner_step_days
        + selection.inner_validation_days
        + selection.inner_evaluation_days
    )
    initial_training_days = len(outer_indices) - reserved
    if initial_training_days < 30:
        raise ValueError("Outer training period is too short for inner model selection.")
    splits: list[InnerSplit] = []
    for index in range(selection.inner_origin_count):
        offset = index * selection.inner_step_days
        training_stop = initial_training_days + offset
        validation_stop = training_stop + selection.inner_validation_days
        evaluation_stop = validation_stop + selection.inner_evaluation_days
        masks: list[NDArray[np.bool_]] = []
        for selected_indices in (
            outer_indices[:training_stop],
            outer_indices[training_stop:validation_stop],
            outer_indices[validation_stop:evaluation_stop],
        ):
            mask = np.zeros_like(outer_training_mask)
            mask[selected_indices] = True
            masks.append(mask)
        splits.append(InnerSplit(index, masks[0], masks[1], masks[2]))
    return tuple(splits)


def _flatten(
    recipe: FundamentalFeatureRecipe,
    targets: NDArray[np.float64],
    mask: NDArray[np.bool_],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Flatten daily arrays of 48 slots into tabular samples."""
    values = recipe.features[mask]
    return values.reshape(-1, values.shape[2]), targets[mask].reshape(-1)


def _prepare(
    recipe: FundamentalFeatureRecipe,
    targets: NDArray[np.float64],
    training_mask: NDArray[np.bool_],
    validation_mask: NDArray[np.bool_],
    evaluation_mask: NDArray[np.bool_],
) -> tuple[PreparedTabularInputs, NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Select columns on training data alone and align targets across all three periods."""
    training_x, training_y = _flatten(recipe, targets, training_mask)
    validation_x, validation_y = _flatten(recipe, targets, validation_mask)
    evaluation_x, evaluation_y = _flatten(recipe, targets, evaluation_mask)
    prepared = prepare_tabular_inputs(
        training_x,
        validation_x,
        evaluation_x,
        recipe.feature_names,
    )
    return prepared, training_y, validation_y, evaluation_y


def _evaluate_candidate(
    model_name: StudyModelName,
    candidate: object,
    splits: tuple[PreparedInnerSplit, ...],
    models: ForecastModels,
) -> tuple[float, ...]:
    """Score one candidate by MAE on the same preprocessed time folds."""
    scores: list[float] = []
    for split in splits:
        point = candidate_point(
            model_name,
            candidate,
            split.inputs,
            split.training_y,
            split.validation_y,
            models,
        )
        scores.append(float(np.mean(np.abs(point - split.evaluation_y))))
    return tuple(scores)


def _score_candidates(
    model_name: StudyModelName,
    selection: FundamentalStudySelection,
    splits: tuple[PreparedInnerSplit, ...],
    models: ForecastModels,
) -> tuple[CandidateScore, ...]:
    """Score configured candidates or Optuna trials only on inner periods."""

    def evaluate(candidate: object) -> tuple[float, ...]:
        """Bind the target model and fixed folds for the selector."""
        return _evaluate_candidate(model_name, candidate, splits, models)

    if selection.method == "optuna" and model_name != "ridge":
        return optimize_candidates(model_name, selection, evaluate)
    return tuple(
        CandidateScore(name, parameters, candidate, evaluate(candidate))
        for name, parameters, candidate in candidate_definitions(model_name, selection)
    )


def select_and_fit_model(
    origin: RollingOriginSplit,
    recipe: FundamentalFeatureRecipe,
    targets: NDArray[np.float64],
    model_name: StudyModelName,
    selection: FundamentalStudySelection,
    models: ForecastModels,
) -> TunedForecast:
    """Select settings across inner origins and forecast the outer period once."""
    inner_splits = build_inner_splits(origin.training_mask, selection)
    prepared_splits = tuple(
        PreparedInnerSplit(
            *_prepare(
                recipe,
                targets,
                split.training_mask,
                split.validation_mask,
                split.evaluation_mask,
            )
        )
        for split in inner_splits
    )
    candidate_scores = _score_candidates(model_name, selection, prepared_splits, models)
    best_index = min(
        range(len(candidate_scores)),
        key=lambda index: (np.mean(candidate_scores[index].fold_scores), index),
    )
    trial_rows = tuple(
        SelectionTrial(
            origin_index=origin.origin_index,
            recipe_name=recipe.name,
            model_name=model_name,
            candidate_name=score.name,
            parameters_json=json.dumps(score.parameters, sort_keys=True),
            mean_inner_mae_yen_per_kwh=float(np.mean(score.fold_scores)),
            fold_mae_json=json.dumps(score.fold_scores),
            selected=index == best_index,
        )
        for index, score in enumerate(candidate_scores)
    )
    selected = candidate_scores[best_index]
    inputs, training_y, validation_y, _ = _prepare(
        recipe,
        targets,
        origin.training_mask,
        origin.validation_mask,
        origin.evaluation_mask,
    )
    output_name = f"{model_name}__{recipe.name}"
    forecast = fit_selected_candidate(
        model_name,
        selected.candidate,
        inputs,
        training_y,
        validation_y,
        models,
        output_name,
    )
    return TunedForecast(
        forecast=forecast,
        recipe_name=recipe.name,
        deployable=recipe.deployable,
        selected_candidate=selected.name,
        selected_parameters_json=json.dumps(selected.parameters, sort_keys=True),
        inner_mae_yen_per_kwh=float(np.mean(selected.fold_scores)),
        trials=trial_rows,
    )
