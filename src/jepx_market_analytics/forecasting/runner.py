"""Compare added features for tabular models and MLPs on identical splits."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.config import ForecastModels
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.model_inputs import (
    neural_settings,
    tabular_arrays,
    tabular_feature_names,
)
from jepx_market_analytics.forecasting.models import fit_lightgbm, fit_ridge
from jepx_market_analytics.forecasting.neural import fit_mlp_ensemble
from jepx_market_analytics.forecasting.preprocessing import (
    PreparedTabularInputs,
    prepare_tabular_inputs,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _FeatureVariant:
    """Store inputs, model name suffix and topology flag for one feature set."""

    suffix: str
    inputs: PreparedTabularInputs
    uses_topology: bool
    uses_fundamentals: bool


def _feature_variants(
    dataset: ForecastDataset,
    training_mask: NDArray[np.bool_],
    validation_mask: NDArray[np.bool_],
    evaluation_mask: NDArray[np.bool_],
    *,
    include_topology_variant: bool,
    include_fundamental_variant: bool,
) -> tuple[_FeatureVariant, ...]:
    """Preprocess each feature set once to give every model the same columns."""
    variants: list[_FeatureVariant] = []
    for suffix, uses_topology, uses_fundamentals in (
        ("", False, False),
        ("_ph", True, False),
        ("_fundamentals", False, True),
    ):
        if uses_topology and (
            not include_topology_variant or dataset.topology_features.shape[1] == 0
        ):
            continue
        if uses_fundamentals and (
            not include_fundamental_variant or dataset.fundamental_features.shape[2] == 0
        ):
            continue
        training, _ = tabular_arrays(
            dataset,
            training_mask,
            include_topology=uses_topology,
            include_fundamentals=uses_fundamentals,
        )
        validation, _ = tabular_arrays(
            dataset,
            validation_mask,
            include_topology=uses_topology,
            include_fundamentals=uses_fundamentals,
        )
        evaluation, _ = tabular_arrays(
            dataset,
            evaluation_mask,
            include_topology=uses_topology,
            include_fundamentals=uses_fundamentals,
        )
        names = tabular_feature_names(
            dataset,
            include_topology=uses_topology,
            include_fundamentals=uses_fundamentals,
        )
        variants.append(
            _FeatureVariant(
                suffix,
                prepare_tabular_inputs(training, validation, evaluation, names),
                uses_topology,
                uses_fundamentals,
            )
        )
    return tuple(variants)


def _diagnostics(inputs: PreparedTabularInputs) -> dict[str, tuple[str, ...]]:
    """Pass common feature diagnostics to each estimator."""
    return {
        "input_feature_names": inputs.input_feature_names,
        "dropped_nonfinite_feature_names": inputs.dropped_nonfinite_feature_names,
        "dropped_constant_feature_names": inputs.dropped_constant_feature_names,
        "out_of_training_range_feature_names": inputs.out_of_training_range_feature_names,
    }


def fit_model_comparison(
    dataset: ForecastDataset,
    training_mask: NDArray[np.bool_],
    validation_mask: NDArray[np.bool_],
    evaluation_mask: NDArray[np.bool_],
    models: ForecastModels,
    *,
    include_topology_variant: bool = True,
    include_fundamental_variant: bool = True,
) -> list[ModelForecast]:
    """Compare Ridge, LightGBM and MLP on the same chronological split and requested features."""
    _, training_targets = tabular_arrays(dataset, training_mask)
    _, validation_targets = tabular_arrays(dataset, validation_mask)
    quantiles = tuple(models.quantiles)
    variants = _feature_variants(
        dataset,
        training_mask,
        validation_mask,
        evaluation_mask,
        include_topology_variant=include_topology_variant,
        include_fundamental_variant=include_fundamental_variant,
    )
    forecasts: list[ModelForecast] = []
    for variant in variants:
        inputs = variant.inputs
        ridge_name = "ridge" + variant.suffix
        logger.info("Training forecast model: %s", ridge_name)
        forecasts.append(
            fit_ridge(
                ridge_name,
                inputs.training,
                training_targets,
                inputs.validation,
                validation_targets,
                inputs.evaluation,
                refit_on_validation=models.refit_on_validation,
                uses_topology=variant.uses_topology,
                **_diagnostics(inputs),
            )
        )
        lightgbm_name = "lightgbm" + variant.suffix
        logger.info("Training forecast model: %s", lightgbm_name)
        forecasts.append(
            fit_lightgbm(
                lightgbm_name,
                inputs.training,
                training_targets,
                inputs.validation,
                validation_targets,
                inputs.evaluation,
                iterations=models.tree_iterations,
                random_seed=models.random_seed,
                quantile_levels=quantiles,
                refit_on_validation=models.refit_on_validation,
                uses_topology=variant.uses_topology,
                **_diagnostics(inputs),
            )
        )
    settings = neural_settings(models)
    for variant in variants:
        if variant.uses_topology:
            continue
        inputs = variant.inputs
        mlp_name = "mlp" + variant.suffix
        logger.info("Training forecast model: %s", mlp_name)
        forecasts.append(
            fit_mlp_ensemble(
                inputs.training,
                training_targets,
                inputs.validation,
                validation_targets,
                inputs.evaluation,
                quantile_levels=quantiles,
                settings=settings,
                random_seeds=tuple(models.random_seeds),
                refit_on_validation=models.refit_on_validation,
                model_name=mlp_name,
                **_diagnostics(inputs),
            )
        )
    return forecasts
