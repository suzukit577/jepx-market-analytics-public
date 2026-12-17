"""予測モデル間で共有する入出力契約を定義する"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class ModelForecast:
    """1つのモデルが出した点予測、分位点予測、学習時間を保持する"""

    model_name: str
    point: NDArray[np.float64]
    quantiles: NDArray[np.float64] | None
    fit_seconds: float
    uses_topology: bool
    input_feature_names: tuple[str, ...] = ()
    dropped_nonfinite_feature_names: tuple[str, ...] = ()
    dropped_constant_feature_names: tuple[str, ...] = ()
    out_of_training_range_feature_names: tuple[str, ...] = ()
    seed_standard_deviation: NDArray[np.float64] | None = None
