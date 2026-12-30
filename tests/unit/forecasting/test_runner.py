"""Check shared execution settings for forecast models."""

from datetime import date

import numpy as np
import pytest
from numpy.typing import NDArray

from jepx_market_analytics.forecasting import runner
from jepx_market_analytics.forecasting.config import ForecastModels
from jepx_market_analytics.forecasting.contracts import ModelForecast
from jepx_market_analytics.forecasting.features import ForecastDataset


def _forecast(name: str, evaluation: NDArray[np.float64]) -> ModelForecast:
    """Return only the selected model name and evaluation day count."""
    days = len(evaluation) // 48
    return ModelForecast(
        model_name=name,
        point=np.zeros((days, 48), dtype=np.float64),
        quantiles=None,
        fit_seconds=0.0,
        uses_topology=False,
    )


def test_market_only_comparison_uses_shared_tabular_model_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run Ridge, LightGBM and MLP even with market history alone."""

    def fake_ridge(
        name: str,
        training: NDArray[np.float64],
        training_targets: NDArray[np.float64],
        validation: NDArray[np.float64],
        validation_targets: NDArray[np.float64],
        evaluation: NDArray[np.float64],
        *,
        uses_topology: bool,
        **options: object,
    ) -> ModelForecast:
        assert len(training) == len(training_targets)
        assert len(validation) == len(validation_targets)
        assert uses_topology is False
        assert options["refit_on_validation"] is True
        return _forecast(name, evaluation)

    def fake_tree(
        name: str,
        training: NDArray[np.float64],
        training_targets: NDArray[np.float64],
        validation: NDArray[np.float64],
        validation_targets: NDArray[np.float64],
        evaluation: NDArray[np.float64],
        **options: object,
    ) -> ModelForecast:
        assert len(training) == len(training_targets)
        assert len(validation) == len(validation_targets)
        assert options["uses_topology"] is False
        return _forecast(name, evaluation)

    def fake_mlp(
        training: NDArray[np.float64],
        training_targets: NDArray[np.float64],
        validation: NDArray[np.float64],
        validation_targets: NDArray[np.float64],
        evaluation: NDArray[np.float64],
        **options: object,
    ) -> ModelForecast:
        assert len(training) == len(training_targets)
        assert len(validation) == len(validation_targets)
        return _forecast(str(options["model_name"]), evaluation)

    monkeypatch.setattr(runner, "fit_ridge", fake_ridge)
    monkeypatch.setattr(runner, "fit_lightgbm", fake_tree)
    monkeypatch.setattr(runner, "fit_mlp_ensemble", fake_mlp)
    dataset = ForecastDataset(
        dates=(date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)),
        base_features=np.broadcast_to(
            np.arange(48, dtype=np.float64)[np.newaxis, :, np.newaxis],
            (3, 48, 2),
        ).copy(),
        topology_features=np.ones((3, 3), dtype=np.float64),
        fundamental_features=np.ones((3, 48, 2), dtype=np.float64),
        targets=np.ones((3, 48), dtype=np.float64),
        base_feature_names=("base_1", "base_2"),
        topology_feature_names=("ph_1", "ph_2", "ph_3"),
        fundamental_feature_names=("fundamental_1", "fundamental_2"),
    )
    models = ForecastModels(
        random_seed=42,
        random_seeds=[42, 43, 44],
        tree_iterations=2,
        neural_epochs=2,
        early_stopping_patience=1,
        batch_size=8,
        learning_rate=0.001,
        hidden_size=8,
        quantiles=[0.1, 0.5, 0.9],
        refit_on_validation=True,
    )
    training = np.asarray([True, False, False], dtype=np.bool_)
    validation = np.asarray([False, True, False], dtype=np.bool_)
    evaluation = np.asarray([False, False, True], dtype=np.bool_)

    forecasts = runner.fit_model_comparison(
        dataset,
        training,
        validation,
        evaluation,
        models,
        include_topology_variant=False,
        include_fundamental_variant=False,
    )

    assert [forecast.model_name for forecast in forecasts] == [
        "ridge",
        "lightgbm",
        "mlp",
    ]
