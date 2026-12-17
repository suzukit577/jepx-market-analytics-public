"""外部予測ライブラリとの数値境界を検査する"""

from __future__ import annotations

import subprocess
import sys
import textwrap


def test_lightgbm_accepts_float64_inputs_at_native_boundary() -> None:
    """LightGBMを隔離実行し、float64入力から日次予測を返すことを確認する"""
    # macOSでは2つのnative runtimeに順序依存があるため、
    # LightGBMとの数値境界だけを別processで検査する
    script = textwrap.dedent(
        """
        import numpy as np

        from jepx_market_analytics.forecasting.models import fit_lightgbm

        rng = np.random.default_rng(7)
        training = rng.normal(size=(240, 8))
        validation = rng.normal(size=(96, 8))
        evaluation = rng.normal(size=(48, 8))
        coefficients = np.linspace(0.1, 0.8, 8)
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
