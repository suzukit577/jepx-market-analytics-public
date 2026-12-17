"""市場因子の共分散を保った正規モンテカルロ法を実行する"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from jepx_market_analytics.analytics.factors import FactorChanges
from jepx_market_analytics.risk.exposure import LinearExposure, factor_weights

FloatVector = NDArray[np.float64]


def gaussian_monte_carlo_losses(
    changes: FactorChanges,
    exposure: LinearExposure,
    simulations: int,
    random_seed: int,
) -> FloatVector:
    """推定した多変量正規分布から因子変化を生成し、円建て損失へ変換する"""
    if simulations < 1_000:
        raise ValueError("裾リスクの計算には1,000回以上のシミュレーションが必要です。")
    mean = np.mean(changes.values_yen_per_kwh, axis=0)
    covariance = np.cov(changes.values_yen_per_kwh, rowvar=False, ddof=1)
    generator = np.random.default_rng(random_seed)
    # 乱数シードを設定に固定し、計算方法の差へ乱数系列の差を混ぜない
    scenarios = generator.multivariate_normal(
        mean=mean,
        cov=covariance,
        size=simulations,
        check_valid="raise",
    )
    return scenarios @ factor_weights(changes, exposure) * 1_000.0
