"""Prepare tabular and daily sequence inputs for forecasting."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.forecasting.config import ForecastModels
from jepx_market_analytics.forecasting.features import ForecastDataset
from jepx_market_analytics.forecasting.neural_training import NeuralSettings


def tabular_arrays(
    dataset: ForecastDataset,
    mask: NDArray[np.bool_],
    *,
    include_topology: bool = False,
    include_fundamentals: bool = False,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Join requested feature blocks and flatten them into slot samples."""
    features = dataset.base_features[mask]
    if include_topology:
        repeated = np.repeat(dataset.topology_features[mask, np.newaxis, :], 48, axis=1)
        features = np.concatenate((features, repeated), axis=2)
    if include_fundamentals:
        features = np.concatenate((features, dataset.fundamental_features[mask]), axis=2)
    return features.reshape(-1, features.shape[2]), dataset.targets[mask].reshape(-1)


def tabular_feature_names(
    dataset: ForecastDataset,
    *,
    include_topology: bool = False,
    include_fundamentals: bool = False,
) -> tuple[str, ...]:
    """Return feature names in tabular column order."""
    names = dataset.base_feature_names
    if include_topology:
        names = (*names, *dataset.topology_feature_names)
    if include_fundamentals:
        names = (*names, *dataset.fundamental_feature_names)
    return names


def neural_settings(models: ForecastModels) -> NeuralSettings:
    """Pass only settings needed by PyTorch from the validated configuration."""
    return NeuralSettings(
        epochs=models.neural_epochs,
        patience=models.early_stopping_patience,
        batch_size=models.batch_size,
        learning_rate=models.learning_rate,
        hidden_size=models.hidden_size,
        random_seed=models.random_seed,
    )
