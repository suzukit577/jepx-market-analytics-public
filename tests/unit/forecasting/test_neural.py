"""Check MLP input and output shapes and aggregation across seeds."""

import numpy as np
import pytest
import torch

from jepx_market_analytics.forecasting import neural
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.neural import QuantileMlp, fit_mlp_ensemble
from jepx_market_analytics.forecasting.neural_training import NeuralSettings


def test_mlp_returns_three_quantiles_per_interval() -> None:
    """Return three quantiles per tabular sample."""
    model = QuantileMlp(input_size=12, hidden_size=16, output_size=3)
    assert model(torch.zeros((5, 12))).shape == (5, 3)


def test_mlp_ensemble_averages_seed_predictions_deterministically(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Return fixed-seed means and slot standard deviations in matching order."""

    def fake_fit(*args: object, settings: NeuralSettings, **kwargs: object) -> ModelForecast:
        point = np.full((1, 48), float(settings.random_seed))
        quantiles = np.repeat(point[:, :, np.newaxis], 3, axis=2)
        return ModelForecast("mlp", point, quantiles, 1.0, False)

    monkeypatch.setattr(neural, "fit_mlp", fake_fit)
    features = np.ones((48, 2), dtype=np.float64)
    targets = np.ones(48, dtype=np.float64)
    settings = NeuralSettings(2, 1, 8, 0.001, 4, 11)
    arguments = {
        "training_features": features,
        "training_targets": targets,
        "validation_features": features,
        "validation_targets": targets,
        "evaluation_features": features,
        "quantile_levels": (0.1, 0.5, 0.9),
        "settings": settings,
        "random_seeds": (11, 12, 13, 14, 15),
        "refit_on_validation": True,
    }

    first = fit_mlp_ensemble(**arguments)  # type: ignore[arg-type]
    second = fit_mlp_ensemble(**arguments)  # type: ignore[arg-type]

    assert np.array_equal(first.point, second.point)
    assert np.all(first.point == 13.0)
    assert first.quantiles is not None and np.all(first.quantiles == 13.0)
    assert first.seed_standard_deviation is not None
    assert np.all(first.seed_standard_deviation == np.std([11.0, 12.0, 13.0, 14.0, 15.0]))
    assert first.fit_seconds == 5.0
