"""Test numerical interfaces with external forecasting libraries."""

from __future__ import annotations

import subprocess
import sys
import textwrap


def test_lightgbm_forecasts_use_float64_inputs_without_an_initial_model_or_shap() -> None:
    """
    Verify forecasts and candidate comparisons omit initial models and feature contribution
    calculations.
    """
    # Two native runtimes depend on initialization order on macOS.
    # Isolate only the LightGBM numerical boundary check in a separate process.
    script = textwrap.dedent(
        """
        from pathlib import Path
        from unittest.mock import patch

        import lightgbm as lgb
        import numpy as np

        from jepx_market_analytics.forecasting.fundamental_candidate_models import candidate_point
        from jepx_market_analytics.forecasting.fundamental_study_config import (
            load_fundamental_study_config,
        )
        from jepx_market_analytics.forecasting.models import fit_lightgbm
        from jepx_market_analytics.forecasting.preprocessing import prepare_tabular_inputs

        rng = np.random.default_rng(7)
        training = rng.normal(size=(240, 8))
        validation = rng.normal(size=(96, 8))
        evaluation = rng.normal(size=(48, 8))
        coefficients = np.linspace(0.1, 0.8, 8)
        config = load_fundamental_study_config(
            Path("configs/forecast-fundamental-study-v1.toml"), verify_database=False
        )
        inputs = prepare_tabular_inputs(
            training, validation, evaluation, tuple(map(str, range(training.shape[1])))
        )

        # CVE-2026-92786 の前提を、実際に学習と予測に渡る引数で検査する
        with (
            patch("lightgbm.sklearn.train", wraps=lgb.train) as train,
            patch.object(
                lgb.Booster, "predict", autospec=True, side_effect=lgb.Booster.predict
            ) as predict,
        ):
            result = fit_lightgbm(
                "lightgbm",
                training,
                training @ coefficients,
                validation,
                validation @ coefficients,
                evaluation,
                iterations=5,
                random_seed=42,
                quantile_levels=(0.1, 0.5, 0.9),
                refit_on_validation=True,
                uses_topology=False,
            )
            point = candidate_point(
                "lightgbm",
                config.selection.lightgbm_candidates[0],
                inputs,
                training @ coefficients,
                validation @ coefficients,
                config.models,
            )

        assert train.called and all(
            call.kwargs["init_model"] is None for call in train.call_args_list
        )
        assert predict.called and all(
            call.kwargs["pred_contrib"] is False for call in predict.call_args_list
        )
        assert point.shape == (48,)
        assert np.isfinite(point).all()
        assert result.point.shape == (1, 48)
        assert result.quantiles is not None
        assert result.quantiles.shape == (1, 48, 3)
        assert np.isfinite(result.point).all()
        assert np.isfinite(result.quantiles).all()
        assert np.array_equal(result.point, result.quantiles[:, :, 1])
        """
    )
    subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
