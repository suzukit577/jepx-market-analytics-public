"""Implement MLP quantile forecasting in PyTorch."""

from __future__ import annotations

from dataclasses import replace
from time import perf_counter
from typing import cast

import numpy as np
import torch
from numpy.typing import NDArray
from torch import Tensor, nn

from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.neural_training import (
    NeuralSettings,
    standardize_features,
    standardize_targets,
    train_quantile_network,
    train_quantile_network_for_epochs,
)


class QuantileMlp(nn.Module):
    """Treat each slot as an independent sample in a small quantile MLP."""

    def __init__(self, input_size: int, hidden_size: int, output_size: int) -> None:
        """Use two hidden layers and light dropout to limit overfitting."""
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(input_size, hidden_size),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_size, hidden_size),
            nn.GELU(),
            nn.Linear(hidden_size, output_size),
        )

    def forward(self, features: Tensor) -> Tensor:
        """Predict multiple quantiles jointly from standardized tabular features."""
        return cast(Tensor, self.network(features))


def fit_mlp(
    training_features: NDArray[np.float64],
    training_targets: NDArray[np.float64],
    validation_features: NDArray[np.float64],
    validation_targets: NDArray[np.float64],
    evaluation_features: NDArray[np.float64],
    *,
    quantile_levels: tuple[float, ...],
    settings: NeuralSettings,
    refit_on_validation: bool,
    model_name: str = "mlp",
    input_feature_names: tuple[str, ...] = (),
    dropped_nonfinite_feature_names: tuple[str, ...] = (),
    dropped_constant_feature_names: tuple[str, ...] = (),
    out_of_training_range_feature_names: tuple[str, ...] = (),
) -> ModelForecast:
    """Train a tabular MLP and return evaluation quantiles."""
    started = perf_counter()
    training_x, validation_x, evaluation_x = standardize_features(
        training_features,
        validation_features,
        evaluation_features,
    )
    training_y, validation_y, target_mean, target_scale = standardize_targets(
        training_targets, validation_targets
    )
    # Fix initial weights as well as training randomness for reproducibility.
    torch.manual_seed(settings.random_seed)
    model = QuantileMlp(training_x.shape[1], settings.hidden_size, len(quantile_levels))
    trained, best_epoch = train_quantile_network(
        model,
        training_x,
        training_y,
        validation_x,
        validation_y,
        quantile_levels,
        settings,
    )
    if refit_on_validation:
        combined_features = np.concatenate((training_features, validation_features), axis=0)
        combined_targets = np.concatenate((training_targets, validation_targets), axis=0)
        combined_x, _, evaluation_x = standardize_features(
            combined_features,
            combined_features,
            evaluation_features,
        )
        combined_y, _, target_mean, target_scale = standardize_targets(
            combined_targets,
            combined_targets,
        )
        torch.manual_seed(settings.random_seed)
        trained = train_quantile_network_for_epochs(
            QuantileMlp(combined_x.shape[1], settings.hidden_size, len(quantile_levels)),
            combined_x,
            combined_y,
            quantile_levels,
            settings,
            best_epoch,
        )
    with torch.no_grad():
        standardized = trained(torch.from_numpy(evaluation_x)).numpy().astype(np.float64)
    quantiles = standardized * target_scale + target_mean
    quantiles = quantiles.reshape(len(quantiles) // 48, 48, len(quantile_levels))
    median_index = quantile_levels.index(0.5)
    return ModelForecast(
        model_name,
        quantiles[:, :, median_index],
        quantiles,
        perf_counter() - started,
        False,
        input_feature_names,
        dropped_nonfinite_feature_names,
        dropped_constant_feature_names,
        out_of_training_range_feature_names,
    )


def fit_mlp_ensemble(
    training_features: NDArray[np.float64],
    training_targets: NDArray[np.float64],
    validation_features: NDArray[np.float64],
    validation_targets: NDArray[np.float64],
    evaluation_features: NDArray[np.float64],
    *,
    quantile_levels: tuple[float, ...],
    settings: NeuralSettings,
    random_seeds: tuple[int, ...],
    refit_on_validation: bool,
    model_name: str = "mlp",
    input_feature_names: tuple[str, ...] = (),
    dropped_nonfinite_feature_names: tuple[str, ...] = (),
    dropped_constant_feature_names: tuple[str, ...] = (),
    out_of_training_range_feature_names: tuple[str, ...] = (),
) -> ModelForecast:
    """
    Average MLP forecasts across seeds and return the standard deviation of point forecasts across
    initializations.
    """
    if len(random_seeds) < 3 or tuple(sorted(set(random_seeds))) != random_seeds:
        raise ValueError("MLP ensemble seeds must be unique, sorted, and contain at least three.")
    forecasts = tuple(
        fit_mlp(
            training_features,
            training_targets,
            validation_features,
            validation_targets,
            evaluation_features,
            quantile_levels=quantile_levels,
            settings=replace(settings, random_seed=seed),
            refit_on_validation=refit_on_validation,
            model_name=model_name,
            input_feature_names=input_feature_names,
            dropped_nonfinite_feature_names=dropped_nonfinite_feature_names,
            dropped_constant_feature_names=dropped_constant_feature_names,
            out_of_training_range_feature_names=out_of_training_range_feature_names,
        )
        for seed in random_seeds
    )
    points = np.stack([forecast.point for forecast in forecasts])
    if any(forecast.quantiles is None for forecast in forecasts):
        raise AssertionError("Every MLP ensemble member must return quantile predictions.")
    quantiles = np.stack([cast(NDArray[np.float64], forecast.quantiles) for forecast in forecasts])
    first = forecasts[0]
    return ModelForecast(
        model_name=model_name,
        point=np.mean(points, axis=0),
        quantiles=np.mean(quantiles, axis=0),
        fit_seconds=sum(forecast.fit_seconds for forecast in forecasts),
        uses_topology=first.uses_topology,
        input_feature_names=first.input_feature_names,
        dropped_nonfinite_feature_names=first.dropped_nonfinite_feature_names,
        dropped_constant_feature_names=first.dropped_constant_feature_names,
        out_of_training_range_feature_names=first.out_of_training_range_feature_names,
        seed_standard_deviation=np.std(points, axis=0),
    )
